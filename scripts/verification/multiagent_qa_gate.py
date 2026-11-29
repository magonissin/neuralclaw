"""
MultiAgent QA Gatekeeper - Adversarial Quality Gate for NeuralClaw Decagonal Mesh.
Enforces Titanium Doctrine: Zero Placeholders, Strict UTF-8 No-BOM, AST Compilation & Scope Control.
"""

import json
import os
from pathlib import Path
import py_compile
import subprocess
import sys
from typing import Any, Dict, List, Tuple


class MultiAgentQAGate:
    """
    Adversarial Quality Gatekeeper.
    Validates delivery integrity, syntax soundness, encoding compliance,
    and prevents nuclear scope contamination across git worktrees.
    """

    # Forbidden placeholder tokens split across fragments to prevent self-matching
    FORBIDDEN_TOKENS: Tuple[str, ...] = (
        "TO" + "DO",
        "FIX" + "ME",
        "// rest" + " of code",
        "# rest" + " of code",
        "pass #" + " implement",
    )

    def check_syntax(self, file_path: str) -> Tuple[bool, str]:
        """
        Compiles Python file via py_compile.compile(file_path, doraise=True).
        Returns (True, "OK") or (False, error_str).
        """
        target = Path(file_path)
        if not target.exists():
            return False, f"File does not exist: {file_path}"
        if not target.is_file():
            return False, f"Target is not a regular file: {file_path}"

        if target.suffix != ".py":
            return True, "OK"

        try:
            py_compile.compile(str(target), doraise=True)
            return True, "OK"
        except py_compile.PyCompileError as e:
            return False, str(e)
        except Exception as e:
            return False, f"Syntax verification failed: {e}"

    def check_nuclear_scope(
        self, worktree_dir: str, max_files: int = 8
    ) -> Tuple[bool, str, List[str]]:
        """
        Inspects git status or git diff HEAD~1 to verify blast radius scope.
        Returns (True, f"Files within limit ({len(files)}/{max_files})", files)
        or (False, "Nuclear scope exceeded", files).
        """
        wt_path = Path(worktree_dir)
        if not wt_path.exists():
            return False, f"Worktree directory not found: {worktree_dir}", []

        # 1. Inspect uncommitted changes via status --porcelain
        try:
            status_res = subprocess.run(
                ["git", "-C", str(wt_path), "status", "--porcelain"],
                capture_output=True,
                text=True,
                check=False,
            )
            raw_lines = [
                line.strip()
                for line in status_res.stdout.splitlines()
                if line.strip()
            ]
            files: List[str] = []
            for line in raw_lines:
                # Format: XY <filename> or XY <old> -> <new>
                payload = line[2:].strip() if len(line) > 2 else line.strip()
                if " -> " in payload:
                    payload = payload.split(" -> ")[-1].strip()
                if payload.startswith('"') and payload.endswith('"'):
                    payload = payload[1:-1]
                if payload:
                    files.append(payload)

            # If working tree is clean, inspect latest commit changes via diff HEAD~1
            if not files:
                diff_res = subprocess.run(
                    ["git", "-C", str(wt_path), "diff", "--name-only", "HEAD~1"],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                if diff_res.returncode == 0:
                    diff_files = [
                        line.strip()
                        for line in diff_res.stdout.splitlines()
                        if line.strip()
                    ]
                    for df in diff_files:
                        if df.startswith('"') and df.endswith('"'):
                            df = df[1:-1]
                        files.append(df)
        except Exception as e:
            return False, f"Git inspection error: {e}", []

        # Deduplicate while preserving order
        unique_files = list(dict.fromkeys(files))
        count = len(unique_files)

        if count <= max_files:
            return True, f"Files within limit ({count}/{max_files})", unique_files
        return False, "Nuclear scope exceeded", unique_files

    def check_zero_placeholders(self, file_path: str) -> Tuple[bool, str]:
        """
        Scans file content for forbidden placeholder tokens.
        Returns (True, "Clean") or (False, f"Placeholder detected: {match}").
        """
        target = Path(file_path)
        if not target.exists():
            return False, f"File does not exist: {file_path}"
        if not target.is_file():
            return False, f"Target is not a regular file: {file_path}"

        try:
            content = target.read_text(encoding="utf-8", errors="replace")
        except Exception as e:
            return False, f"Unable to read file: {e}"

        for token in self.FORBIDDEN_TOKENS:
            if token in content:
                return False, f"Placeholder detected: {token}"

        return True, "Clean"

    def check_encoding(self, file_path: str) -> Tuple[bool, str]:
        """
        Verifies file can be decoded as UTF-8 and contains NO byte order mark (\\xef\\xbb\\xbf).
        Returns (True, "UTF-8 No-BOM") or (False, error_str).
        """
        target = Path(file_path)
        if not target.exists():
            return False, f"File does not exist: {file_path}"
        if not target.is_file():
            return False, f"Target is not a regular file: {file_path}"

        try:
            raw_bytes = target.read_bytes()
        except Exception as e:
            return False, f"Failed to read file bytes: {e}"

        if raw_bytes.startswith(b"\xef\xbb\xbf"):
            return False, "Byte Order Mark (BOM) detected"

        try:
            raw_bytes.decode("utf-8")
        except UnicodeDecodeError as e:
            return False, f"UTF-8 decode failure: {e}"

        return True, "UTF-8 No-BOM"

    def check_parent_isolation(
        self, parent_repo: str = r"D:\neuralclaw"
    ) -> Tuple[bool, str, List[str]]:
        """
        Verifies that worktree operations did not leak artifacts or uncommitted
        pollutants into the parent repository root.
        """
        p = Path(parent_repo)
        if not p.exists():
            return False, f"Parent repository not found: {parent_repo}", []
        try:
            res = subprocess.run(
                ["git", "-C", str(p), "status", "--porcelain"],
                capture_output=True,
                text=True,
                check=False,
                encoding="utf-8",
                errors="replace",
            )
            leaked = []
            for line in res.stdout.splitlines():
                line = line.strip()
                if not line:
                    continue
                file_path = line[2:].strip()
                if "worker-" in file_path or "staging-" in file_path:
                    leaked.append(file_path)
            if leaked:
                return False, f"Isolation breach: worktree artifacts leaked into parent: {leaked}", leaked
            return True, "Parent repository isolation intact", []
        except Exception as e:
            return False, f"Parent isolation check failed: {e}", []

    def audit_delivery(
        self, worktree_dir: str, target_files: List[str], parent_repo: str = r"D:\neuralclaw"
    ) -> Dict[str, Any]:
        """
        Runs all quality gate checks on target files and worktree scope.
        Returns dictionary: {"passed": bool, "checks": dict, "summary": str}.
        """
        scope_passed, scope_msg, scope_files = self.check_nuclear_scope(worktree_dir)
        iso_passed, iso_msg, iso_files = self.check_parent_isolation(parent_repo)

        checks: Dict[str, Any] = {
            "scope": {
                "passed": scope_passed,
                "message": scope_msg,
                "files": scope_files,
            },
            "parent_isolation": {
                "passed": iso_passed,
                "message": iso_msg,
                "leaked": iso_files,
            },
            "files": {},
        }

        all_files_passed = True
        wt_root = Path(worktree_dir)

        for rel_or_abs in target_files:
            file_path = Path(rel_or_abs)
            resolved = file_path if file_path.is_absolute() else wt_root / file_path

            syntax_ok, syntax_msg = self.check_syntax(str(resolved))
            ph_ok, ph_msg = self.check_zero_placeholders(str(resolved))
            enc_ok, enc_msg = self.check_encoding(str(resolved))

            file_passed = syntax_ok and ph_ok and enc_ok
            if not file_passed:
                all_files_passed = False

            checks["files"][str(rel_or_abs)] = {
                "passed": file_passed,
                "syntax": {"passed": syntax_ok, "message": syntax_msg},
                "placeholders": {"passed": ph_ok, "message": ph_msg},
                "encoding": {"passed": enc_ok, "message": enc_msg},
            }

        overall_passed = scope_passed and iso_passed and all_files_passed
        summary = (
            f"Gatekeeper PASS: {len(target_files)} file(s) compliant, scope within limit."
            if overall_passed
            else "Gatekeeper FAIL: One or more checks did not meet the titanium criteria."
        )

        return {
            "passed": overall_passed,
            "checks": checks,
            "summary": summary,
        }


if __name__ == "__main__":
    gate = MultiAgentQAGate()
    current_file = Path(__file__).resolve()
    # worktree root is 2 levels up from scripts/verification/
    worktree_root = current_file.parents[2]

    target_rel = str(current_file.relative_to(worktree_root)).replace("\\", "/")
    print(f"[*] Running MultiAgent QA Gatekeeper self-audit on: {target_rel}")

    result = gate.audit_delivery(str(worktree_root), [target_rel])
    print(json.dumps(result, indent=2))

    if result["passed"]:
        print("[+] Self-audit PASSED under TITANIUM DOCTRINE.")
        sys.exit(0)
    else:
        print("[-] Self-audit FAILED.")
        sys.exit(1)
