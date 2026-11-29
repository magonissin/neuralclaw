import ast
import json
import sqlite3
import os

_DB_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))), ".claw")
_DB_PATH = os.path.join(_DB_DIR, "causal_memory.db")

def parse_ast_dependencies(file_path: str) -> list[str]:
    """Varredura JIT AST. Retorna imports diretos do arquivo."""
    deps = set()
    if not os.path.exists(file_path):
        return []
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            tree = ast.parse(f.read(), filename=file_path)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    deps.add(alias.name)
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    deps.add(node.module)
    except Exception:
        pass
    return list(deps)

def get_file_blast_radius(target_files: list[str], max_depth: int = 2, top_n: int = 10) -> str:
    """Consulta O(1) no banco causal, fallback AST. Rastreio topológico decapitado."""
    results = []
    
    conn = None
    try:
        if os.path.exists(_DB_PATH):
            conn = sqlite3.connect(_DB_PATH)
    except Exception:
        pass

    for t_file in target_files:
        deps = []
        found_in_db = False
        
        # 1. Tentar pegar da causal_memory (WAL log)
        if conn:
            try:
                # Buscar o último evento desse arquivo
                cur = conn.execute("SELECT dependencies FROM causal_events WHERE file_path LIKE ? ORDER BY timestamp DESC LIMIT 1", (f"%{t_file}%",))
                row = cur.fetchone()
                if row and row[0]:
                    try:
                        parsed = json.loads(row[0])
                        if isinstance(parsed, list):
                            deps = parsed
                            found_in_db = True
                    except: pass
            except Exception:
                pass
                
        # 2. Fallback JIT (ast) se não tiver no banco
        if not found_in_db:
            deps = parse_ast_dependencies(t_file)
            
        # Pega reverse dependencies (Mock/Simples no SQLite)
        rev_deps = []
        if conn:
            try:
                basename = t_file.split('/')[-1].split('\\')[-1].replace('.py', '')
                cur = conn.execute("SELECT file_path FROM causal_events WHERE dependencies LIKE ? LIMIT ?", (f"%{basename}%", top_n))
                rev_deps = [r[0] for r in cur.fetchall()]
            except Exception:
                pass
                
        results.append({
            "target": t_file,
            "direct_deps": deps[:top_n],
            "reverse_deps_critical": rev_deps,
            "depth_analyzed": max_depth,
            "risk_level": "HIGH" if len(rev_deps) > 3 else "MODERATE"
        })
        
    if conn:
        conn.close()
        
    return json.dumps(results[:top_n], indent=2)
