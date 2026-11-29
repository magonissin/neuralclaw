"""
[NC-07] NeuralClaw Tunnels - Roteamento RAG Inter-Projetos
Doutrina: Titanium | Absolute Lean
Filosofia MemPalace-SOTA: Max Hops = 2 e Visited Sets.
"""

from typing import List, Dict, Any, Set
import sys

def traverse_tunnels(client, initial_query: str, starting_project: str, max_hops: int = 2) -> List[Dict[str, Any]]:
    """
    Percorre túneis RAG de forma lazy. Evita Loop infinito com Visited Set.
    Busca documentos do projeto atual. Se no metadata o documento apontar para 
    outro projeto (dependência), permitimos o hop (salto), até o max_hops.
    """
    try:
        collection = client.get_collection("nc_active_rag")
    except Exception:
        return []

    visited_docs = set()
    visited_projects = {starting_project}
    
    results = []
    projects_to_search = [starting_project]
    current_hop = 0
    
    while projects_to_search and current_hop <= max_hops:
        next_projects = set()
        
        for project_id in projects_to_search:
            try:
                # Similaridade Pura na Wing (Tenant O(1))
                query_res = collection.query(
                    query_texts=[initial_query],
                    n_results=3, # Lean top-K
                    where={"project_id": project_id}
                )
                
                if not query_res['ids'] or not query_res['ids'][0]:
                    continue
                    
                for i, doc_id in enumerate(query_res['ids'][0]):
                    if doc_id in visited_docs:
                        continue
                    
                    visited_docs.add(doc_id)
                    meta = query_res['metadatas'][0][i]
                    doc_text = query_res['documents'][0][i]
                    
                    results.append({
                        "id": doc_id,
                        "text": doc_text,
                        "metadata": meta,
                        "hop": current_hop
                    })
                    
                    # Tunneled To Constraint 
                    # Garante que saltos aconteçam se o código avisar que usa uma base comum
                    if 'tunneled_to' in meta and meta['tunneled_to'] not in visited_projects:
                        next_projects.add(meta['tunneled_to'])
                        visited_projects.add(meta['tunneled_to'])
            except Exception as e:
                sys.stderr.write(f"[TUNNEL_WARN] Falha ao buscar projeto {project_id}: {e}\n")
                
        projects_to_search = list(next_projects)
        current_hop += 1
        
    return results
