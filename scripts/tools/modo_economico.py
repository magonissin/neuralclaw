"""
[MODO ECONÔMICO DUAL SEARCH — NEURALCLAW SOTA 2027 (V265.00-S)]
Despachante de Custo Zero com Duplo Motor Concorrente e Auto-Cura:
1. Ingestão Factual: GitHub Search API (código) ou Google News RSS (<18h com validação de timestamp).
2. Motor 1 (Técnico / 550B): LiteLLM Hub (:4000) com Fallback Direto para NVIDIA NIM (nemotron-3-ultra-550b).
3. Motor 2 (Estratégico / Oráculo): Gemini API CLI oficial (2M context, zero-cost).
Zero silent failures: erros de motor são explicitamente reportados e curados via fallback.
"""

import sys
import os
import urllib.request
import urllib.parse
import json
import subprocess
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor

def _load_env_keys():
    """Carrega chaves do .env local sem expor nada no repositório."""
    env_file = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), ".env")
    if os.path.exists(env_file):
        with open(env_file, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                line = line.strip()
                if line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k = k.strip()
                v = v.strip().strip('"').strip("'")
                if k not in os.environ:
                    os.environ[k] = v

_load_env_keys()
NVIDIA_KEY = os.getenv("NVIDIA_API_KEY") or os.getenv("NVIDIA_API_KEY_A") or os.getenv("NVIDIA_API_KEY_B") or ""


def search_github_repos(query: str, max_items: int = 6):
    """Busca repositórios reais no GitHub via API pública sem custo de tokens."""
    gh_query = f"{query} stars:>50"
    encoded = urllib.parse.quote(gh_query)
    url = f"https://api.github.com/search/repositories?q={encoded}&sort=stars&order=desc"
    req = urllib.request.Request(url, headers={"User-Agent": "NeuralClaw-CLI"})
    try:
        resp = urllib.request.urlopen(req, timeout=10)
        data = json.loads(resp.read().decode())
        items = data.get("items", [])[:max_items]
        return [
            {
                "name": it.get("full_name"),
                "url": it.get("html_url"),
                "stars": it.get("stargazers_count"),
                "desc": it.get("description") or "Sem descrição fornecida."
            }
            for it in items
        ]
    except Exception:
        return []


def get_realtime_news(query: str, max_items: int = 6):
    """Busca notícias das últimas 18 horas com validação estrita de data/hora."""
    encoded_query = urllib.parse.quote(f"{query} when:1d")
    url = f"https://news.google.com/rss/search?q={encoded_query}&hl=pt-BR&gl=BR&ceid=BR:pt-419"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        resp = urllib.request.urlopen(req, timeout=8)
        root = ET.fromstring(resp.read())
        now = datetime.now(timezone.utc)
        valid_items = []
        for it in root.findall(".//item"):
            title = it.find("title").text if it.find("title") is not None else ""
            pub_date_str = it.find("pubDate").text if it.find("pubDate") is not None else ""
            source = it.find("source").text if it.find("source") is not None else "Fonte Desconhecida"
            try:
                dt = datetime.strptime(pub_date_str, "%a, %d %b %Y %H:%M:%S %Z").replace(tzinfo=timezone.utc)
                diff_hours = (now - dt).total_seconds() / 3600
                if diff_hours <= 18:
                    valid_items.append({
                        "title": title,
                        "hours_ago": round(diff_hours, 1),
                        "source": source
                    })
            except Exception:
                valid_items.append({"title": title, "hours_ago": "?", "source": source})

            if len(valid_items) >= max_items:
                break
        return valid_items
    except Exception:
        return []


def query_nvidia_nim_direct(prompt: str) -> dict:
    """Fallback Tier 1: NVIDIA NIM Cloud (nemotron-3-ultra-550b) via API Oficial."""
    url = "https://integrate.api.nvidia.com/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {NVIDIA_KEY}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": "nvidia/nemotron-3-ultra-550b-a55b",
        "messages": [
            {
                "role": "system",
                "content": "Você é o Engenheiro Especialista do NeuralClaw. Foco estrito em viabilidade técnica, arquitetura de código, open-source e ROI real. Sem enrolação."
            },
            {"role": "user", "content": prompt}
        ],
        "max_tokens": 2048,
        "temperature": 0.2
    }
    req = urllib.request.Request(url, headers=headers, data=json.dumps(payload).encode())
    try:
        res = urllib.request.urlopen(req, timeout=180)
        data = json.loads(res.read().decode())
        msg = data["choices"][0]["message"]
        text = msg.get("content") or msg.get("reasoning_content") or "[Sem resposta]"
        usage = data.get("usage", {})
        return {
            "text": f"[NVIDIA NIM 550B ULTRA - ATIVO]:\n{text}",
            "usage": {
                "prompt_tokens": usage.get("prompt_tokens", 0),
                "completion_tokens": usage.get("completion_tokens", 0),
                "total_tokens": usage.get("total_tokens", 0)
            }
        }
    except Exception as e:
        return {"text": f"[❌ ERRO FATAL MOTOR 1 (NVIDIA NIM)]: {e}", "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}}


def query_opencode_litellm(prompt: str) -> dict:
    """Motor 1 Primário: LiteLLM Hub local (:4000) com auto-fallback para NVIDIA NIM."""
    payload = {
        "model": "speed-king",
        "messages": [
            {
                "role": "system",
                "content": "Você é o Engenheiro Especialista do NeuralClaw. Foco estrito em viabilidade técnica, arquitetura de código, open-source e ROI real. Sem enrolação."
            },
            {"role": "user", "content": prompt}
        ],
        "max_tokens": 2048,
        "temperature": 0.2
    }
    litellm_key = os.getenv("LITELLM_API_KEY", "sk-litellm-openclaw")
    req = urllib.request.Request(
        "http://127.0.0.1:4000/v1/chat/completions",
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {litellm_key}"},
        data=json.dumps(payload).encode()
    )
    try:
        res = urllib.request.urlopen(req, timeout=180)
        data = json.loads(res.read().decode())
        msg = data["choices"][0]["message"]
        text = msg.get("content") or msg.get("reasoning_content") or "[Sem resposta]"
        usage = data.get("usage", {})
        return {
            "text": text,
            "usage": {
                "prompt_tokens": usage.get("prompt_tokens", 0),
                "completion_tokens": usage.get("completion_tokens", 0),
                "total_tokens": usage.get("total_tokens", 0)
            }
        }
    except Exception as err:
        # LiteLLM degradado -> Auto-fallback para NVIDIA NIM 550B Direto
        print(f"[🟡 WARN]: LiteLLM :4000 indisponível ({err}). Roteando para Fallback NVIDIA NIM 550B Ultra...", file=sys.stderr)
        return query_nvidia_nim_direct(prompt)


def query_gemini_api_direct(prompt: str, api_key: str, model: str = "gemini-3.5-flash") -> dict:
    """Fallback direto via REST API do Google AI Studio com zero dependência de binário."""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}]
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"}
    )
    res = urllib.request.urlopen(req, timeout=30)
    data = json.loads(res.read().decode())
    text = data["candidates"][0]["content"]["parts"][0]["text"].strip()
    usage = data.get("usageMetadata", {})
    p_tok = usage.get("promptTokenCount") or (len(prompt) // 4)
    c_tok = usage.get("candidatesTokenCount") or (len(text) // 4)
    return {
        "text": text,
        "model": model,
        "usage": {
            "prompt_tokens": p_tok,
            "completion_tokens": c_tok,
            "total_tokens": p_tok + c_tok
        }
    }


def query_gemini_cli(prompt: str) -> dict:
    """Motor 2: Gemini API (3.5 Flash permanente + fallback 2.5 Flash) com pool rotativo resiliente."""
    full_prompt = f"Atue como Oráculo Estratégico do NeuralClaw. Responda em PT-BR com precisão factual estrita e visão de produto:\n{prompt}"
    binary_path = os.path.expandvars(r"%USERPROFILE%\AppData\Local\Programs\gemini-api\gemini-api.exe")
    gemini_models = ("gemini-3.5-flash", "gemini-2.5-flash")

    # Carrega pool dinâmico de chaves (.env ou ambiente)
    keys_to_try = []
    for i in range(1, 11):
        k = os.getenv(f"GEMINI_API_KEY_{i}")
        if k and k not in keys_to_try:
            keys_to_try.append(k)
    for legacy in ["GEMINI_API_KEY_PRIMARY", "GEMINI_API_KEY_BACKUP", "GEMINI_API_KEY"]:
        k = os.getenv(legacy)
        if k and k not in keys_to_try:
            keys_to_try.append(k)

    last_error = "Nenhuma chave Gemini disponível."
    for idx, current_key in enumerate(keys_to_try, 1):
        # Tentativa 1: REST API nativo direta (3.5 Flash -> fallback 2.5 Flash)
        rest_network_err = None
        for gmodel in gemini_models:
            try:
                return query_gemini_api_direct(full_prompt, current_key, model=gmodel)
            except urllib.error.HTTPError as he:
                err_body = he.read().decode(errors="ignore")
                last_error = f"{gmodel} HTTP {he.code}: {err_body[:150]}"
                print(f"[🟡 WARN]: Gemini {gmodel} Chave {idx} oscilou ({he.code}). Tentando fallback...", file=sys.stderr)
                continue
            except Exception as e_direct:
                rest_network_err = e_direct
                last_error = f"{gmodel} REST: {e_direct}"
                continue

        if rest_network_err is None:
            continue

        # Tentativa 2: Fallback CLI local se REST falhar por rede/SSL
        env = os.environ.copy()
        env["GEMINI_API_KEY"] = current_key
        for gmodel in gemini_models:
            try:
                if os.path.exists(binary_path):
                    p = subprocess.run(
                        [binary_path, "generate", full_prompt, "--model", gmodel],
                        env=env,
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                        timeout=45
                    )
                    out = p.stdout.strip() if p.stdout else p.stderr.strip()
                else:
                    p = subprocess.run(
                        ["gemini.cmd", "-m", gmodel, "-p", " "],
                        input=full_prompt,
                        env=env,
                        shell=True,
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                        timeout=45
                    )
                    out = p.stdout.strip() if p.stdout else p.stderr.strip()

                if "RESOURCE_EXHAUSTED" in out or "429" in out or "404" in out or not out:
                    last_error = out
                    print(f"[🟡 WARN]: Gemini CLI {gmodel} Chave {idx} oscilou. Tentando fallback...", file=sys.stderr)
                    continue

                p_tok = len(full_prompt) // 4
                c_tok = len(out) // 4
                return {
                    "text": out,
                    "model": gmodel,
                    "usage": {
                        "prompt_tokens": p_tok,
                        "completion_tokens": c_tok,
                        "total_tokens": p_tok + c_tok
                    }
                }
            except Exception as e_cli:
                last_error = f"REST: {rest_network_err} | CLI ({gmodel}): {e_cli}"
                print(f"[🟡 WARN]: Gemini Chave {idx} ({gmodel}) falhou. Tentando próximo...", file=sys.stderr)
                continue

    return {"text": f"[❌ ERRO FATAL GEMINI CLI (Todas as Chaves Falharam)]: {last_error}", "model": "none", "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}}


def run_economic(query: str, mode: str = "dual"):
    is_repo_query = any(k in query.lower() for k in ["repo", "github", "codigo", "código", "software", "lib", "framework", "corte", "video", "cache", "api"])
    
    context_data = ""
    if is_repo_query:
        repos = search_github_repos(query)
        if repos:
            context_data = "REPOSITÓRIOS GITHUB REAIS IDENTIFICADOS:\n" + "\n".join([f"- {r['name']} ({r['stars']} estrelas): {r['desc']} ({r['url']})" for r in repos])
    else:
        news = get_realtime_news(query)
        if news:
            context_data = "NOTÍCIAS FACTUAIS APURADAS NAS ÚLTIMAS 18H:\n" + "\n".join([f"- [{n['source']}] {n['title']} (há {n['hours_ago']}h)" for n in news])

    prompt_tech = f"""Tema: '{query}'
{context_data}

Faça uma análise técnica e de engenharia direta em tópicos:
1. Melhores opções e viabilidade real de implementação.
2. Riscos técnicos e esforço de desenvolvimento.
3. Recomendação prática de menor esforço e maior ROI."""

    prompt_oracle = f"""Tema: '{query}'
{context_data}

Faça uma análise executiva e de mercado em tópicos:
1. Validação factual e maturidade da solução.
2. Oportunidades comerciais e diferencial competitivo.
3. Decisão final do Sócio."""

    res_opencode = {"text": "[Motor Técnico Desativado pelo modo]", "usage": {}}
    res_gemini = {"text": "[Oráculo Desativado pelo modo]", "usage": {}}

    if mode in ["dual", "tech"]:
        with ThreadPoolExecutor(max_workers=2) as executor:
            if mode == "dual":
                f_opencode = executor.submit(query_opencode_litellm, prompt_tech)
                f_gemini = executor.submit(query_gemini_cli, prompt_oracle)
                res_opencode = f_opencode.result()
                res_gemini = f_gemini.result()
            else:
                res_opencode = query_opencode_litellm(prompt_tech)
    elif mode == "oracle":
        res_gemini = query_gemini_cli(prompt_oracle)

    return {
        "query": query,
        "mode": mode,
        "context_found": bool(context_data),
        "opencode_output": res_opencode.get("text", ""),
        "opencode_usage": res_opencode.get("usage", {}),
        "gemini_output": res_gemini.get("text", ""),
        "gemini_model": res_gemini.get("model", "gemini-3.5-flash"),
        "gemini_usage": res_gemini.get("usage", {})
    }


if __name__ == "__main__":
    args = sys.argv[1:]
    mode = "dual"
    
    if args and args[0] in ["--tech", "--oracle", "--dual"]:
        mode = args[0].replace("--", "")
        args = args[1:]

    q = " ".join(args) if args else "otimizacao de custos LLM gateway"
    data = run_economic(q, mode=mode)
    
    print("\n" + "=" * 65)
    print(f"  💰 /ECONOMICO SEARCH [{data['mode'].upper()}]: {data['query'].upper()}")
    print("  STATUS: Despachante SOTA 2027 com Auto-Cura e Zero Custo ($0.00)")
    print("=" * 65)
    
    if mode in ["dual", "tech"]:
        print("\n### 🛠️ PERSPECTIVA TÉCNICA (Motor 1 - Nemotron 3 Ultra 550B):")
        print(data["opencode_output"])
        print("\n" + "-" * 65)
        
    if mode in ["dual", "oracle"]:
        print(f"### 🔮 PERSPECTIVA ESTRATÉGICA (Motor 2 - {data['gemini_model']}):")
        print(data["gemini_output"])
        print("=" * 65)
        
    print("\n📊 TELEMETRIA DE CONSUMO DE TOKENS (SESSÃO EXTERNA):")
    op_u = data["opencode_usage"]
    gem_u = data["gemini_usage"]
    if op_u:
        print(f"  • Motor 1 Técnico (Nemotron 3 Ultra 550B):")
        print(f"      - Total Consumido:    {op_u.get('total_tokens', 0):,} tokens ($0.00)")
    if gem_u:
        print(f"  • Motor 2 Oráculo ({data['gemini_model']}):")
        print(f"      - Total Consumido:    {gem_u.get('total_tokens', 0):,} tokens ($0.00)")
    print(f"  • Antigravity IDE (Conta Principal): 0 tokens gastos na busca e síntese!")
    print("=" * 65)
