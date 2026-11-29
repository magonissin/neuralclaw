import sys
import os
import json
import httpx
from rich.console import Console
from rich.markdown import Markdown
from rich.live import Live

console = Console()

GATEWAY_URL = os.getenv("CLAW_GATEWAY", "http://localhost:18789/v1/chat/completions")
TIMEOUT_PULMAO = 300.0  # Pulmão de 300s (V111.3)

def main():
    if len(sys.argv) < 2:
        console.print("[red]Uso: python claw-cli.py 'Seu prompt aqui'[/red]")
        sys.exit(1)

    user_query = sys.argv[1]

    # Prepara o Payload para a Malha Decagonal (alvo primário: Gateway -> @build)
    payload = {
        # O modelo exato pode ser configurado, assumiremos o roteamento de fallbacks no LiteLLM
        "model": "speed-king",
        "messages": [
            {"role": "system", "content": "Você é o Agente @build (Forja Códigos/Cirurgião). Aja sob a Doutrina Titanium."},
            {"role": "user", "content": user_query}
        ],
        "stream": True,
        # HACK DE VRAM VETA A LIMPEZA: reduz latência de 15s para 1.5s travando o modelo na GPU
        "options": {
            "num_keep": -1
        },
        # HACK DE SYNERGY: Limpa cabeçalhos Anthropic no Tier C via LiteLLM
        "drop_params": True
    }

    console.print(f"[bold cyan]⚡ INICIANDO CLAW-CODE CLI (Pulmão: 300s)[/bold cyan]")
    console.print(f"[dim]Alvo Tático: {GATEWAY_URL}[/dim]\n")

    response_text = ""
    # Streaming com httpx assegura SSE parsing robusto
    try:
        with httpx.Client(timeout=TIMEOUT_PULMAO) as client:
            # Emprega geradores iterativos para montar a view via Rich Live Markdown
            with client.stream("POST", GATEWAY_URL, json=payload) as r:
                r.raise_for_status()
                with Live(Markdown(""), refresh_per_second=10) as live:
                    for line in r.iter_lines():
                        if line.startswith("data: "):
                            data_str = line[6:]
                            if data_str.strip() == "[DONE]":
                                break
                            try:
                                chunk = json.loads(data_str)
                                delta = chunk["choices"][0]["delta"].get("content", "")
                                if delta:
                                    response_text += delta
                                    # Renderiza via Live Markdown dinâmico
                                    live.update(Markdown(response_text))
                            except json.JSONDecodeError:
                                pass
                            except KeyError:
                                pass
    except httpx.ReadTimeout:
        console.print(f"\n[red]❌ ERRO: Timeout (Regra do Pulmão de 300s) estourado.[/red]")
        sys.exit(1)
    except Exception as e:
        console.print(f"\n[red]❌ ERRO DE COMUNICAÇÃO: {e}[/red]")
        sys.exit(1)

    print("\n")
    console.print("[bold green]✅ STRIKE CLI CONCLUÍDO COM SUCESSO.[/bold green]")

if __name__ == "__main__":
    main()
