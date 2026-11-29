import sqlite3
import json
import threading
import sys
import os
import subprocess

TASK_DB_PATH = r"%USERPROFILE%\.openclaw\workspaces\mvp\database.db"

def _task_db_conn():
    """Conexão lean ao banco de tarefas do workspace."""
    conn = sqlite3.connect(TASK_DB_PATH, timeout=5)
    conn.row_factory = sqlite3.Row
    return conn

def sync_to_vector(task_id: int, payload: dict):
    """Hook assíncrono para espelhar estado físico no ChromaDB (T6.3)."""
    try:
        from vector_indexer import index_document, CHROMA_DB_PATH
        import chromadb

        # 1. Conecta ao motor vetorial
        client = chromadb.PersistentClient(path=CHROMA_DB_PATH)
        doc_id = f"task_{task_id}"
        text_content = json.dumps(payload, ensure_ascii=False)
        metadata = {"task_id": str(task_id), "source": "dispatcher"}

        # 2. Upsert Híbrido
        index_document(client, doc_id, text_content, metadata)

        # 3. Limpa a Flag (Conexão Isolada Thread-Safe)
        with _task_db_conn() as conn:
            conn.execute("UPDATE task_queue SET vector_dirty = 0 WHERE id = ?", (task_id,))
            conn.commit()
    except Exception as e:
        sys.stderr.write(f"[VECTOR-SYNC] ❌ FALHA CRÍTICA na task {task_id}: {e}\n")
        import traceback
        traceback.print_exc(file=sys.stderr)

def get_task_attempts(task_id: int) -> int:
    """Retorna o número de tentativas de auto-reparo de uma tarefa."""
    try:
        with _task_db_conn() as conn:
            row = conn.execute("SELECT attempts FROM task_queue WHERE id = ?", (task_id,)).fetchone()
            return row["attempts"] if row else 0
    except Exception:
        return 0

def update_task_status(task_id: int, status: str, last_error: str = ""):
    """Marca o status final de uma tarefa no banco."""
    try:
        with _task_db_conn() as conn:
            conn.execute(
                "UPDATE task_queue SET status = ?, last_error = ?, vector_dirty = 1 WHERE id = ?",
                (status, last_error[:500], task_id)
            )
            conn.commit()

        # Disparo Fire-and-Forget (T6.2)
        threading.Thread(
            target=sync_to_vector,
            args=(task_id, {"status": status, "last_error": last_error}),
            daemon=True
        ).start()
    except Exception as e:
        sys.stderr.write(f"[UNDEADLIST] Falha ao atualizar status: {e}\n")

def update_task_attempts(task_id: int, attempts: int, last_error: str = ""):
    """Incrementa o contador de tentativas e registra o erro."""
    try:
        with _task_db_conn() as conn:
            conn.execute(
                "UPDATE task_queue SET attempts = ?, last_error = ?, status = 'retrying', vector_dirty = 1 WHERE id = ?",
                (attempts, last_error[:500], task_id)
            )
            conn.commit()

        # Disparo Fire-and-Forget (T6.2)
        threading.Thread(
            target=sync_to_vector,
            args=(task_id, {"attempts": attempts, "last_error": last_error, "status": "retrying"}),
            daemon=True
        ).start()
    except Exception as e:
        sys.stderr.write(f"[UNDEADLIST] Falha ao incrementar attempts: {e}\n")

async def heal_cycle(task_id: int, target_file: str):
    """Protocolo de auto-cura OODA Loop via async-bash.py (MAX 3 tentativas)."""
    attempts = get_task_attempts(task_id)
    if attempts >= 2:
        update_task_status(task_id, "FAILED", "HARD_ABORT: Max retries (2) reached for Absolute Lean compliance.")
        sys.stderr.write("[UNDEADLIST] ❌ FALHA CATASTRÓFICA. Guilhotina Alpha ativada. Escalando.\n")
        return False

    update_task_attempts(task_id, attempts + 1, f"Iniciando auto-cura em {target_file}")
    sys.stderr.write(f"[UNDEADLIST] Tentativa {attempts + 1}/3 para {target_file}...\n")

    # Invocação Segura via async-bash
    cmd = ["python", r"scripts\core\async-bash.py", "--cmd", f'python "{target_file}"', "--timeout", "30"]
    cwd = os.getcwd()

    try:
        check = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd)
        # Processa o output que o async-bash devolve no print
        # Tolerância a linhas indesejadas, procurando pela string valid_json
        lines = check.stdout.strip().split('\n')
        # tenta parear o array unido. se falhar, itera do fim p início até o primeiro json válido
        try:
            result = json.loads('\n'.join(lines))
        except Exception:
            try:
                result = json.loads(lines[-1])
            except Exception:
                result = {}
        exit_code = result.get("exit_code", -1)
        stderr_tail = result.get("stderr_tail", "")
    except Exception as e:
        exit_code = -1
        stderr_tail = f"Falha catastrófica no async-bash: {e} | stdout cru: {check.stdout if 'check' in locals() else ''}"

    if exit_code != 0:
        ast_ctx = ""
        try:
            from utils.ast_reader import extract_ast_signatures
            ast_map = extract_ast_signatures(target_file)
            fname = os.path.basename(target_file)
            if ast_map and fname in ast_map:
                ast_ctx = f"\n[Referência AST para o Bisturi V2]:\n{ast_map[fname]}"
        except Exception:
            pass

        prompt_cura = (
            f"[SISTEMA: AUTO-CORREÇÃO | Tentativa {attempts + 1}/3]\n"
            f"❌ FATAL ERROR NO TESTE: {stderr_tail}\n"
            f"🛠️ DIRETRIZ BISTURI V2: Use a ferramenta ReplaceChunk focada exclusivamente na procedência da falha."
            f"{ast_ctx}"
        )
        return prompt_cura

    update_task_status(task_id, "done")
    sys.stderr.write(f"[UNDEADLIST] ✅ {target_file} curado e executado com sucesso.\n")
    return True
