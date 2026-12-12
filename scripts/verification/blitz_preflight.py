"""Blitzkrieg preflight check script (fail-closed)."""

from __future__ import annotations

import argparse
import ctypes
import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Any


class _MemoryStatusEx(ctypes.Structure):
    _fields_ = [
        ("dwLength", ctypes.c_ulong),
        ("dwMemoryLoad", ctypes.c_ulong),
        ("ullTotalPhys", ctypes.c_ulonglong),
        ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong),
        ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong),
        ("ullAvailVirtual", ctypes.c_ulonglong),
        ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


def _get_free_ram_gb() -> tuple[float | None, str | None]:
    if sys.platform == "win32":
        try:
            stat = _MemoryStatusEx()
            stat.dwLength = ctypes.sizeof(_MemoryStatusEx)
            if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
                return None, "GlobalMemoryStatusEx returned False"
            return round(stat.ullAvailPhys / (1024**3), 3), None
        except Exception as exc:
            return None, f"GlobalMemoryStatusEx failed: {exc}"

    try:
        meminfo = Path("/proc/meminfo").read_text(encoding="utf-8")
        for line in meminfo.splitlines():
            if line.startswith("MemAvailable:"):
                kb = int(line.split()[1])
                return round(kb / (1024**2), 3), None
        return None, "MemAvailable not found in /proc/meminfo"
    except Exception as exc:
        return None, f"Failed to read free RAM: {exc}"


def check_git_clean(cwd: Path) -> tuple[dict[str, Any], str | None]:
    try:
        proc = subprocess.run(
            ["git", "-C", str(cwd), "status", "--porcelain"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "timeout"}, "git status --porcelain timed out after 10s"
    except Exception as exc:
        return {"ok": False, "error": str(exc)}, f"git status failed: {exc}"

    if proc.returncode != 0:
        err = proc.stderr.strip() or f"returncode={proc.returncode}"
        return {"ok": False, "returncode": proc.returncode, "error": err}, f"git status failed: {err}"

    dirty = [line for line in proc.stdout.splitlines() if line.strip()]
    if dirty:
        return {"ok": False, "dirty_count": len(dirty)}, f"git working tree is not clean ({len(dirty)} entries)"
    return {"ok": True}, None


def check_index_lock(cwd: Path) -> tuple[dict[str, Any], str | None]:
    lock_path = cwd / ".git" / "index.lock"
    try:
        exists = lock_path.exists()
    except Exception as exc:
        return {"ok": False, "path": str(lock_path), "error": str(exc)}, f"failed to inspect index.lock: {exc}"

    if exists:
        return {"ok": False, "path": str(lock_path)}, f"git index.lock exists at {lock_path}"
    return {"ok": True, "path": str(lock_path)}, None


def check_ram_gb(min_gb: float) -> tuple[dict[str, Any], str | None]:
    free_gb, err = _get_free_ram_gb()
    if free_gb is None:
        return {"ok": False, "free_gb": None, "min_gb": min_gb, "error": err}, f"ram check failed: {err}"

    ok = free_gb >= min_gb
    reason = None if ok else f"free RAM {free_gb} GB is below minimum {min_gb} GB"
    return {"ok": ok, "free_gb": free_gb, "min_gb": min_gb}, reason


def check_worktree_dir(worktree_dir: Path) -> tuple[dict[str, Any], str | None]:
    try:
        worktree_dir.mkdir(parents=True, exist_ok=True)
        probe = worktree_dir / f".blitz_preflight_probe_{os.getpid()}"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        return {"ok": True, "path": str(worktree_dir)}, None
    except Exception as exc:
        return (
            {"ok": False, "path": str(worktree_dir), "error": str(exc)},
            f"worktree_dir {worktree_dir} is not writable: {exc}",
        )


def check_verify_gate(cwd: Path) -> tuple[dict[str, Any], str | None]:
    gate_path = cwd / "scripts" / "verification" / "verify_gate.py"
    try:
        exists = gate_path.is_file()
    except Exception as exc:
        return {"ok": False, "path": str(gate_path), "error": str(exc)}, f"verify_gate check failed: {exc}"

    if not exists:
        return {"ok": False, "path": str(gate_path)}, f"verify_gate.py not found at {gate_path}"
    return {"ok": True, "path": str(gate_path)}, None


def run_preflight(cwd: Path, min_ram_gb: float, worktree_dir: Path) -> dict[str, Any]:
    checks: dict[str, dict[str, Any]] = {}
    blocking_reasons: list[str] = []

    runners = [
        ("git_clean", lambda: check_git_clean(cwd)),
        ("index_lock", lambda: check_index_lock(cwd)),
        ("ram_gb", lambda: check_ram_gb(min_ram_gb)),
        ("worktree_dir", lambda: check_worktree_dir(worktree_dir)),
        ("verify_gate", lambda: check_verify_gate(cwd)),
    ]

    for name, fn in runners:
        result, reason = fn()
        checks[name] = result
        if not result.get("ok", False):
            blocking_reasons.append(reason or f"{name} check failed")

    return {
        "go": len(blocking_reasons) == 0,
        "checks": checks,
        "blocking_reasons": blocking_reasons,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Blitzkrieg preflight checks.")
    parser.add_argument("--cwd", default=".", help="Repository path (default: .)")
    parser.add_argument("--min-ram-gb", type=float, default=3.5, help="Minimum free RAM in GB (default: 3.5)")
    parser.add_argument(
        "--worktree-dir",
        default=r"D:\neuralclaw-worktrees",
        help=r"Worktree root directory (default: D:\neuralclaw-worktrees)",
    )
    parser.add_argument("--json", action="store_true", help="Print JSON output to stdout")
    args = parser.parse_args(argv)

    report = run_preflight(
        cwd=Path(args.cwd).resolve(),
        min_ram_gb=args.min_ram_gb,
        worktree_dir=Path(args.worktree_dir),
    )

    if args.json:
        print(json.dumps(report, ensure_ascii=False))
    else:
        status = "GO" if report["go"] else "NO-GO"
        print(f"Preflight: {status}")
        for reason in report["blocking_reasons"]:
            print(f"- {reason}")

    return 0 if report["go"] else 1


if __name__ == "__main__":
    sys.exit(main())
