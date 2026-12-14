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


def get_latest_transcript() -> str | None:
    files = glob.glob(BRAIN_GLOB)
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


def get_last_step_index(path: str) -> int:
    last_idx = -1
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    last_idx = max(last_idx, int(json.loads(line).get("step_index", -1)))
                except Exception:
                    continue
    except OSError:
        pass
    return last_idx


def main() -> None:
    current_file: str | None = None
    last_step = -1
    print("[agy_autocopy_notify] Watcher iniciado.", flush=True)

    while True:
        latest = get_latest_transcript()
        if latest and latest != current_file:
            current_file = latest
            last_step = get_last_step_index(current_file)
            print(f"[agy_autocopy_notify] Monitorando: {current_file} (step>{last_step})", flush=True)

        if current_file and os.path.exists(current_file):
            try:
                with open(current_file, "r", encoding="utf-8", errors="ignore") as f:
                    for line in f:
                        line = line.strip()
                        if not line:
                            continue
                        try:
                            entry = json.loads(line)
                        except Exception:
                            continue
                        idx = int(entry.get("step_index", -1))
                        if idx <= last_step:
                            continue
                        last_step = idx
                        text = extract_final_response(entry)
                        if text:
                            copy_to_clipboard(text)
                            preview = text.splitlines()[0][:80]
                            show_toast("Antigravity concluiu", f"Copiado: {preview}")
                            print(f"[agy_autocopy_notify] Copiado step {idx} ({len(text)} chars)", flush=True)
            except OSError:
                pass

        time.sleep(1.0)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("[agy_autocopy_notify] Encerrado.")
