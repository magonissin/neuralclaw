"""
ERGO 1.0 Dual-API Client & CLI
Module: scripts.tools.ergo_client

Routes text-only / long-context (up to 1M tokens) requests to Amazon Ergo 1.0
via:
  1) Local LiteLLM (:4000, model='ergo-experimental') if online
  2) Direct Numes API (https://api.numes.ai/api/v1, NUMES_API_KEY)
  3) Direct Coarena API (https://api.coarena.ai/v1, COARENA_API_KEY)
With optional fallback to NVIDIA NIM if both Ergo providers are unavailable.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

BASE_DIR = str(Path(__file__).resolve().parents[2])
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from scripts.tools.agnostico_llm import _load_env, _sanitize

ERGO_DIRECT_MODEL = "amazon/ergo-1.0:free"
DEFAULT_SYSTEM = (
    "Você é um assistente técnico objetivo do NeuralClaw. "
    "Responda com precisão factual e sem enrolação."
)


def _post_ergo(
    url: str,
    api_key: str,
    model: str,
    system: str,
    prompt: str,
    max_tokens: int,
    timeout: int,
) -> str:
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": _sanitize(system)},
            {"role": "user", "content": _sanitize(prompt)},
        ],
        "max_tokens": max(256, max_tokens),
        "temperature": 0.2,
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
            "User-Agent": "NeuralClaw-Ergo/1.0",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        msg = data["choices"][0]["message"]
        text = msg.get("content") or msg.get("reasoning_content") or ""
        text = text.strip()
        if not text:
            raise ValueError("Empty content returned by provider")
        return text


def ask_ergo(
    prompt: str,
    *,
    system: str = DEFAULT_SYSTEM,
    max_tokens: int = 1500,
    use_litellm: bool = True,
    allow_nim_fallback: bool = False,
) -> Dict[str, Any]:
    """Queries Amazon Ergo 1.0 across LiteLLM :4000, Numes, and Coarena."""
    if not prompt or not prompt.strip():
        return {
            "success": False,
            "provider": None,
            "model": ERGO_DIRECT_MODEL,
            "content": None,
            "latency_ms": 0,
            "errors": ["Empty prompt rejected."],
        }

    _load_env()
    candidates: List[Tuple[str, str, str, str, int]] = []
    if use_litellm:
        candidates.append((
            "litellm",
            "http://127.0.0.1:4000/v1/chat/completions",
            os.getenv("LITELLM_API_KEY", "sk-litellm-openclaw"),
            "ergo-experimental",
            45,
        ))
    if numes_key := os.getenv("NUMES_API_KEY", "").strip():
        candidates.append((
            "numes",
            "https://api.numes.ai/api/v1/chat/completions",
            numes_key,
            ERGO_DIRECT_MODEL,
            45,
        ))
    if coarena_key := os.getenv("COARENA_API_KEY", "").strip():
        candidates.append((
            "coarena",
            "https://api.coarena.ai/v1/chat/completions",
            coarena_key,
            ERGO_DIRECT_MODEL,
            8,
        ))
    if allow_nim_fallback:
        nim_key = (os.getenv("NVIDIA_API_KEY_A") or os.getenv("NVIDIA_API_KEY_B") or "").strip()
        if nim_key:
            candidates.append((
                "nvidia_nim",
                "https://integrate.api.nvidia.com/v1/chat/completions",
                nim_key,
                "nvidia/nemotron-3.5-lightning-30b-a3b",
                30,
            ))

    errors: List[str] = []
    for name, url, key, model, timeout in candidates:
        t0 = time.perf_counter()
        try:
            content = _post_ergo(url, key, model, system, prompt, max_tokens, timeout)
            return {
                "success": True,
                "provider": name,
                "model": model,
                "content": content,
                "latency_ms": round((time.perf_counter() - t0) * 1000),
                "errors": errors,
            }
        except Exception as exc:
            errors.append(f"{name}: {exc}")

    return {
        "success": False,
        "provider": None,
        "model": ERGO_DIRECT_MODEL,
        "content": None,
        "latency_ms": 0,
        "errors": errors or ["No ERGO API keys configured in .env."],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Query Amazon Ergo 1.0 via Numes/Coarena.")
    parser.add_argument("prompt", help="Prompt text to send to Ergo 1.0")
    parser.add_argument("--system", default=DEFAULT_SYSTEM, help="System instruction")
    parser.add_argument("--max-tokens", type=int, default=1500, help="Max completion tokens (>=256)")
    parser.add_argument("--no-litellm", action="store_true", help="Skip localhost:4000")
    parser.add_argument("--nim-fallback", action="store_true", help="Allow NVIDIA NIM fallback")
    parser.add_argument("--file", default="", help="Optional file path to append to prompt")
    parser.add_argument("--json", action="store_true", help="Print JSON output")
    args = parser.parse_args()

    full_prompt = args.prompt
    if args.file:
        target = Path(args.file)
        if not target.is_file():
            print(f"[ERRO] File not found: {args.file}", file=sys.stderr)
            return 1
        file_text = target.read_text(encoding="utf-8", errors="replace")
        full_prompt = f"{args.prompt}\n\n--- CONTEÚDO ({target.name}) ---\n{file_text}"

    res = ask_ergo(
        full_prompt,
        system=args.system,
        max_tokens=args.max_tokens,
        use_litellm=not args.no_litellm,
        allow_nim_fallback=args.nim_fallback,
    )
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    elif res["success"]:
        print(f"[{res['provider']} | {res['latency_ms']}ms]\n{res['content']}")
    else:
        print(f"[ERRO] {'; '.join(res['errors'])}", file=sys.stderr)
    return 0 if res["success"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
