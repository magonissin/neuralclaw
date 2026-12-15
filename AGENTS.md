# AGENTS.md — NeuralClaw Shared Agent Constitution

## Environment & Shell
- **OS / Shell:** Windows + PowerShell 5.1 (`;` instead of `&&` or `||`; no POSIX-only flags like `head -n` or `rm -rf`).
- **Workspace Root:** `D:\neuralclaw` (when running inside a Git worktree, operate strictly inside the assigned worktree path).
- **Encoding:** Always write files in UTF-8 without BOM.

## Engineering & Quality Gates
- **StaticSyntaxGate:** Validate every modified Python file with `python -c "import ast; ast.parse(open(r'<file>', encoding='utf-8').read())"` before finishing.
- **Path & Async Discipline:** Anchor runtime paths with `os.path.abspath(__file__)` or `Path(__file__).resolve()`; never run blocking I/O or CPU-heavy tasks directly inside `asyncio` / FastAPI event loops.
- **No Silent Failures:** Never swallow exceptions or return fake success payloads; log or propagate errors explicitly.
- **Zero Slop:** No commented-out legacy blocks, no temporary debug prints, no orphan test databases in root. Tests live in `tests/`.
- **Security:** Never commit `.env`, API keys, tokens, or PII.

## Verification Commands
- Syntax check: `python -c "import ast; ast.parse(open(r'<target.py>', encoding='utf-8').read())"`
- Test suite: `python -m pytest tests/ -v`

## Factory LOCAL Topology & Radio Gate
- **Sockets:** `:4000` (LiteLLM/NIM Router) | `:4096` (OpenCode Engine) | `:4097` (NeuralClaw Daemon) | `:8787` (Dashboard) | `:11434` (Ollama Local) | `:6379` (Redis Cache) | `:9333` (Watchdog/Radio)
- **Engines:** Gemini CLI (2M Oracle) | OpenCode (Terminal Surgeon via `:4000`) | Local Qwen (Offline Fallback)
- **Full topology reference:** `D:\neuralclaw\MEMORY.md`
- **Radio Gate:** On formal workflow closures (`/SELAR`, `/SALVAR`, `/PURGA`), emit `python D:\neuralclaw\scripts\bridge\emit_radio.py "Resumo executivo"`.
