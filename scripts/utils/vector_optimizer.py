import os
import sys
import time
import chromadb
import argparse
from rich.console import Console

# Injetar o path para os utils locais
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
try:
    from vector_indexer import CHROMA_DB_PATH
except ImportError:
    CHROMA_DB_PATH = os.path.join(os.environ.get("USERPROFILE"), ".openclaw", "chroma_db")

# Blindagem UTF-8
if sys.stdout.encoding != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')

console = Console()

# REGRA DE ENGESSAMENTO: Coleções que NUNCA devem ser deletadas
PROTECTED_COLLECTIONS = ["core", "docs", "specs", "vault"]

def clear_telemetry(client: chromadb.PersistentClient, days: int) -> int:
    """
    Purga vetores da collection_telemetry mais antigos que `days` dias.
    Idempotente: se nao encontrar nada, retorna 0.
    """
    TELEMETRY_COLLECTION = "collection_telemetry"
    try:
        collection = client.get_collection(TELEMETRY_COLLECTION)
    except Exception:
        return 0

    cutoff = time.time() - (days * 86400)
    try:
        # Purge via where: ChromaDB nao suporta filtro por created_at nativo,
        # mas vetores ingeridos com metadado 'ingested_at' (float) podem ser filtrados.
        # Para vetores sem o campo, deletamos a collection inteira e recriamos vazia.
        all_docs = collection.get(include=["metadatas"])
        ids_to_delete = []
        for doc_id, meta in zip(all_docs.get("ids", []), all_docs.get("metadatas", [])):
            ingested_at = (meta or {}).get("ingested_at", 0)
            if ingested_at and float(ingested_at) < cutoff:
                ids_to_delete.append(doc_id)
        if ids_to_delete:
            collection.delete(ids=ids_to_delete)
        return len(ids_to_delete)
    except Exception:
        return 0

def main():
    parser = argparse.ArgumentParser(description="Podador Vetorial Titanium")
    parser.add_argument("--force", action="store_true", help="Executa a deleção física das coleções não protegidas")
    parser.add_argument("--clear-telemetry", action="store_true", help="Purga vetores de telemetria mais antigos que --days dias")
    parser.add_argument("--days", type=int, default=2, help="Janela de retencao de telemetria em dias (default: 2)")
    args = parser.parse_args()

    if not os.path.exists(CHROMA_DB_PATH):
        print(f"❌ ChromaDB não encontrado: {CHROMA_DB_PATH}", file=sys.stderr)
        sys.exit(1)

    try:
        client = chromadb.PersistentClient(path=CHROMA_DB_PATH)

        if args.clear_telemetry:
            deleted = clear_telemetry(client, args.days)
            console.print(f"[bold green]TELEMETRY PURGE:[/bold green] {deleted} vetores deletados (janela: {args.days}d).")
            return

        collections_objs = client.list_collections()

        if not collections_objs:
            return

        deleted_count = 0
        targets = []
        for coll_item in collections_objs:
            coll_name = coll_item.name if hasattr(coll_item, "name") else str(coll_item)
            if coll_name in PROTECTED_COLLECTIONS:
                continue

            targets.append(coll_name)
            if args.force:
                client.delete_collection(name=coll_name)
                deleted_count += 1

        if args.force and deleted_count > 0:
            console.print(f"[bold green]STRIKE CONCLUÍDO:[/bold green] {deleted_count} coleções purgadas.")
        elif not args.force and targets:
            console.print(f"[bold yellow]PENDENTE PODA:[/bold yellow] {len(targets)} coleções identificadas. Use --force.")

    except Exception as e:
        print(f"❌ ERRO NA EXECUÇÃO: {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
