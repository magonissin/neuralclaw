"""
Agnostic LLM HTTP helper for NeuralClaw workflows.
Routes to local LiteLLM (:4000) by default (e.g. ergo-experimental)
with transparent fallback to NVIDIA NIM direct if :4000 is offline.
"""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request

_SECRET_RE = re.compile(
    r"(sk-[A-Za-z0-9_-]{16,}|AIza[0-9A-Za-z_-]{20,}|coa_[0-9A-Za-z_-]{8,}|ghp_[0-9A-Za-z]{20,}|nvapi-[0-9A-Za-z_-]{20,})"
)


def _sanitize(text: str) -> str:
    return _SECRET_RE.sub("[REDACTED_SECRET]", text)


def _load_env() -> None:
    env_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
        ".env",
    )
    if not os.path.exists(env_path):
        return
    with open(env_path, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k, v = k.strip(), v.strip().strip('"').strip("'")
            if k not in os.environ:
                os.environ[k] = v


def _post_chat(url: str, api_key: str, model: str, system: str, prompt: str, timeout: int = 45) -> str:
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": _sanitize(system)},
            {"role": "user", "content": _sanitize(prompt)},
        ],
        "max_tokens": 4096,
        "temperature": 0.2,
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
            "User-Agent": "NeuralClaw-Agnostic/1.0",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        msg = data["choices"][0]["message"]
        return (msg.get("content") or msg.get("reasoning_content") or "").strip()


def ask_llm(system: str, prompt: str, model: str = "ergo-experimental", timeout: int = 45) -> str:
    """Queries LiteLLM (:4000) first; falls back to NVIDIA NIM direct if :4000 is offline."""
    _load_env()
    try:
        litellm_key = os.getenv("LITELLM_API_KEY", "sk-litellm-openclaw")
        return _post_chat(
            "http://127.0.0.1:4000/v1/chat/completions",
            litellm_key,
            model,
            system,
            prompt,
            timeout=timeout,
        )
    except Exception as err_4000:
        nim_key = os.getenv("NVIDIA_API_KEY_A") or os.getenv("NVIDIA_API_KEY_B") or ""
        if not nim_key:
            raise RuntimeError(f"LiteLLM :4000 offline ({err_4000}) e sem NVIDIA_API_KEY no .env.")
        return _post_chat(
            "https://integrate.api.nvidia.com/v1/chat/completions",
            nim_key,
            "nvidia/nemotron-3.5-lightning-30b-a3b",
            system,
            prompt,
            timeout=30,
        )
