import sqlite3
import sys

TASK_DB_PATH = r"%USERPROFILE%\.openclaw\workspaces\mvp\database.db"

def migrate():
    print(f"[*] Iniciando migraÃ§Ã£o tÃ¡tica: {TASK_DB_PATH}")
    try:
        conn = sqlite3.connect(TASK_DB_PATH)
        # HACK: Evita bloqueios de leitura/escrita simultÃ¢nea
        conn.execute("PRAGMA busy_timeout=20000;")

        print("[*] Injetando coluna vector_dirty...")
        try:
            conn.execute("ALTER TABLE task_queue ADD COLUMN vector_dirty INTEGER DEFAULT 0")
            conn.commit()
            print("âœ… SUCESSO: Coluna injetada no metal.")
        except sqlite3.OperationalError as e:
            if "duplicate column name" in str(e).lower():
                print("âœ… SKIP: Coluna jÃ¡ existe. Ignorando pacificamente.")
            else:
                raise e

        conn.close()
    except Exception as e:
        print(f"â Œ ERRO CRÃ TICO NA MIGRAÃ‡ÃƒO: {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    migrate()
