# -*- coding: utf-8 -*-
"""
vector_query.py - Motor CLI de Busca Vetorial Dual [V105.4]
Doutrina: Absolute Lean | Zero-Guessing | M2M Ready
"""
import sys
import os
import argparse

# Força a raiz do projeto no path para encontrar o módulo 'scripts'
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
# Força o diretório 'scripts' no path para resolver imports internos (ex: 'utils')
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

try:
    import chromadb
    from scripts.vector_indexer import dual_search, CHROMA_DB_PATH
except ImportError as e:
    sys.stderr.write(f"ERRO DE IMPORTAÇÃO: {e}\n")
    sys.stderr.write(f"PYTHONPATH: {sys.path}\n")
    sys.exit(1)

def print_result_block(idx, source, collection, distance, text):
    """Renderiza a saída no padrão visual M2M."""
    print(f"\n[{idx}] -----------------------------------------------------")
    print(f"ALVO  : {source} | SCORE: {distance:.4f} | ROTA: {collection}")
    print("---------------------------------------------------------")
    print(f"{text.strip()}")
    print("---------------------------------------------------------")

def main():
    parser = argparse.ArgumentParser(description="Nexus de Busca Vetorial Dual (Lite/Core)")
    parser.add_argument("query", type=str, help="Texto da busca semântica")
    parser.add_argument("--collection", type=str, default="collection_core",
                        choices=["collection_core", "collection_lite", "collection_telemetry"],
                        help="Alvo da busca. Default: collection_core")
    parser.add_argument("--n", type=int, default=3, help="Número de resultados. Default: 3")
    parser.add_argument("--exact", type=str, help="Filtro exato (task_id)")
    parser.add_argument("--json", action="store_true", help="Saída em formato JSON estrito para M2M")

    args = parser.parse_args()

    try:
        client = chromadb.PersistentClient(path=CHROMA_DB_PATH)
    except Exception as e:
        sys.stderr.write(f"ERRO AO ABRIR COFRE VETORIAL: {e}\n")
        sys.exit(1)

    try:
        engine, results, latency = dual_search(
            client=client,
            query=args.query,
            n_results=args.n,
            exact_id=args.exact,
            collection_name=args.collection
        )
    except Exception as e:
        sys.stderr.write(f"FALHA CATASTRÓFICA NA BUSCA: {e}\n")
        sys.exit(1)

    # Extraindo resultados do ChromaDB
    docs = results['documents'][0] if results and results.get('documents') and results['documents'][0] else []
    metas = results['metadatas'][0] if results and results.get('metadatas') and results.get('documents') and results['documents'][0] else []
    dists = results['distances'][0] if results and results.get('distances') and results.get('documents') and results['documents'][0] else []

    if args.json:
        # PUREZA JSON M2M
        output = {
            "engine": engine,
            "latency_s": round(latency, 3),
            "results": []
        }
        for i in range(len(docs)):
            source = str(metas[i].get('source', 'UNKNOWN')) if isinstance(metas[i], dict) else 'UNKNOWN'
            file_name = str(metas[i].get('file', '')) if isinstance(metas[i], dict) else ''
            output["results"].append({
                "source": f"{source}/{file_name}" if file_name else source,
                "score": float(dists[i]) if isinstance(dists, list) and len(dists) > i else 0.0,
                "content": str(docs[i])
            })
        import json
        print(json.dumps(output, ensure_ascii=False, indent=2))
        sys.exit(0)

    print(f"*** INICIANDO BUSCA: '{args.query}' ***\n")

    for i in range(len(docs)):
        # Garantia de tipagem via default fallback dict/float.
        source = str(metas[i].get('source', 'UNKNOWN')) if isinstance(metas[i], dict) else 'UNKNOWN'
        file_name = str(metas[i].get('file', '')) if isinstance(metas[i], dict) else ''
        full_source = f"{source}/{file_name}" if file_name else source

        print_result_block(
            idx=i+1,
            source=full_source,
            collection=engine,
            distance=float(dists[i]) if isinstance(dists, list) and len(dists) > i else 0.0,
            text=str(docs[i])
        )

    print(f"\n*** BUSCA CONCLUÍDA | LATÊNCIA: {latency:.3f}s | MOTOR: {engine} ***")

if __name__ == "__main__":
    # Blindagem UTF-8 para Windows
    if sys.stdout.encoding != "utf-8":
        sys.stdout.reconfigure(encoding="utf-8")
    main()
