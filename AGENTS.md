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
