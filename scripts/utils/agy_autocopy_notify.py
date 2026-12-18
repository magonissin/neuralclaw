"""Watcher leve para copiar a resposta final do Antigravity e exibir Toast no Windows."""

import glob
import json
import os
import subprocess
import threading
import time
import tkinter as tk
import winsound

BRAIN_GLOB = os.path.join(
    os.path.expanduser("~"),
    ".gemini",
    "antigravity",
    "brain",
    "*",
    ".system_generated",
    "logs",
    "transcript.jsonl",
)

CODEX_GLOBS = [
    os.path.join(os.path.expanduser("~"), ".codex", "sessions", "*", "*", "*", "*.jsonl"),
    os.path.join(r"D:\.codex-pessoal", "sessions", "*", "*", "*", "*.jsonl"),
]


def get_latest_file(patterns: str | list[str]) -> str | None:
    if isinstance(patterns, str):
        patterns = [patterns]
    files: list[str] = []
    for p in patterns:
        files.extend(glob.glob(p))
    if not files:
        return None
    return max(files, key=os.path.getmtime)


def copy_to_clipboard(text: str) -> None:
    subprocess.run(
        ["clip.exe"],
        input=text.encode("utf-16-le"),
        check=True,
    )


def show_toast(title: str, message: str) -> None:
    def _run() -> None:
        try:
            winsound.MessageBeep(winsound.MB_ICONASTERISK)
            root = tk.Tk()
            root.overrideredirect(True)
            root.attributes("-topmost", True)
            root.configure(bg="#181a1f")

            frame = tk.Frame(root, bg="#181a1f", highlightbackground="#00e5ff", highlightthickness=1, padx=14, pady=10)
            frame.pack(fill="both", expand=True)

            tk.Label(frame, text=title, fg="#00e5ff", bg="#181a1f", font=("Segoe UI", 10, "bold"), anchor="w").pack(fill="x")
            tk.Label(frame, text=message, fg="#eceff1", bg="#181a1f", font=("Segoe UI", 9), anchor="w", wraplength=300, justify="left").pack(fill="x", pady=(4, 0))

            root.update_idletasks()
            w, h = root.winfo_width(), root.winfo_height()
            x = root.winfo_screenwidth() - w - 20
            y = root.winfo_screenheight() - h - 60
            root.geometry(f"{w}x{h}+{x}+{y}")

            root.after(4000, root.destroy)
            root.mainloop()
        except Exception as e:
            print(f"[agy_autocopy_notify] Erro ao exibir popup: {e}", flush=True)

    threading.Thread(target=_run, daemon=True).start()


def extract_final_response(entry: dict) -> str | None:
    if (
        entry.get("source") == "MODEL"
        and entry.get("type") == "PLANNER_RESPONSE"
        and entry.get("status") == "DONE"
        and not entry.get("tool_calls")
    ):
        text = entry.get("response") or entry.get("content") or ""
        return text.strip() or None
    return None


def extract_codex_response(entry: dict) -> str | None:
    if entry.get("type") == "event_msg":
        payload = entry.get("payload") or {}
        if payload.get("type") == "task_complete":
            text = payload.get("last_agent_message") or ""
            return text.strip() or None
    return None


def get_last_index(path: str, key: str) -> int:
    last_idx = -1
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    last_idx = max(last_idx, int(json.loads(line).get(key, -1)))
                except Exception:
                    continue
    except OSError:
        pass
    return last_idx


def main() -> None:
    agy_file: str | None = None
    agy_step = -1
    codex_file: str | None = None
    codex_ord = -1
    print("[agy_autocopy_notify] Watcher iniciado (Antigravity + Codex CLI).", flush=True)

    while True:
        latest_agy = get_latest_file(BRAIN_GLOB)
        if latest_agy and latest_agy != agy_file:
            agy_file = latest_agy
            agy_step = get_last_index(agy_file, "step_index")

        if agy_file and os.path.exists(agy_file):
            try:
                with open(agy_file, "r", encoding="utf-8", errors="ignore") as f:
                    for line in f:
                        line = line.strip()
                        if not line:
                            continue
                        try:
                            entry = json.loads(line)
                        except Exception:
                            continue
                        idx = int(entry.get("step_index", -1))
                        if idx <= agy_step:
                            continue
                        agy_step = idx
                        text = extract_final_response(entry)
                        if text:
                            copy_to_clipboard(text)
                            preview = text.splitlines()[0][:80]
                            show_toast("Antigravity concluiu", f"Copiado: {preview}")
            except OSError:
                pass

        latest_codex = get_latest_file(CODEX_GLOBS)
        if latest_codex and latest_codex != codex_file:
            codex_file = latest_codex
            codex_ord = get_last_index(codex_file, "ordinal")

        if codex_file and os.path.exists(codex_file):
            try:
                with open(codex_file, "r", encoding="utf-8", errors="ignore") as f:
                    for line in f:
                        line = line.strip()
                        if not line:
                            continue
                        try:
                            entry = json.loads(line)
                        except Exception:
                            continue
                        idx = int(entry.get("ordinal", -1))
                        if idx <= codex_ord:
                            continue
                        codex_ord = idx
                        text = extract_codex_response(entry)
                        if text:
                            copy_to_clipboard(text)
                            preview = text.splitlines()[0][:80]
                            show_toast("Codex CLI concluiu", f"Copiado: {preview}")
            except OSError:
                pass

        time.sleep(1.0)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("[agy_autocopy_notify] Encerrado.")
