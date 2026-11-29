#!/usr/bin/env python3
"""
claw-fetch.py — Utilitário CLI para Scraping (Agent Tool)
Hacks: Context Bypass (Salva num markdown temporário) e Timeout.
"""
import sys
import os
import argparse

try:
    import requests
    from bs4 import BeautifulSoup
    import urllib3
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
except ImportError:
    print("❌ FETCH FAILED: requests ou beautifulsoup4 não instalados.", file=sys.stderr)
    sys.exit(1)

def main():
    parser = argparse.ArgumentParser(description="Claw Fetch - Pescador Leve")
    parser.add_argument("--url", required=True, help="URL para fazer o parse")
    parser.add_argument("--out", default=r"D:\neuralclaw\tmp_pesca.md", help="Arquivo de destino (Context Bypass)")
    args = parser.parse_args()

    url = args.url
    out_file = os.path.abspath(args.out)

    try:
        # verify=False para evitar bloqueios de SSL em redes locais/proxies
        response = requests.get(url, timeout=10, verify=False)
        response.raise_for_status()
    except requests.RequestException as e:
        print(f"❌ FETCH ABORTED — Falha na rede: {e}", file=sys.stderr)
        sys.exit(1)

    soup = BeautifulSoup(response.text, "html.parser")

    # Extrai subtítulo limpo
    for script in soup(["script", "style", "nav", "footer", "header", "aside"]):
        script.decompose()

    text = soup.get_text(separator="\n", strip=True)
    body_clean = "\n".join([line for line in text.splitlines() if line.strip()])

    # Hack 2: Context Bypass
    try:
        with open(out_file, "w", encoding="utf-8", newline="\n") as f:
            f.write(f"# Pescado de: {url}\n\n{body_clean}")
        print(f"[OK] Crawl de {url} finalizado.\n--> Salvo em Quarentena de Contexto: {out_file}\n--> Use `view_file {out_file}` para ler (Limita estouro de tokens).")
    except IOError as e:
         print(f"❌ FETCH FAILED: Erro de IO ao salvar bypass - {e}", file=sys.stderr)
         sys.exit(1)

if __name__ == "__main__":
    main()
