import hashlib, json, sys, os
from pathlib import Path

# [UNIFY GATE V260] - REALITY ENFORCER
# Decisions: HASH_VALIDATION | ROI_GATE | AUTO_SKILL_TRIGGER

METRICS_PATH = Path(r"D:\neuralclaw\memory\metrics\last_postmortem.json")

def check_roi_gate():
    if not METRICS_PATH.exists():
        return False, 0.0
    try:
        with open(METRICS_PATH, 'r') as f:
            data = json.load(f)
            roi = data.get("roi_score", 0.0)
            return roi >= 0.9, roi
    except:
        return False, 0.0

def compute_state_hash(root: str) -> str:
    hasher = hashlib.sha256()
    for p in Path(root).rglob("**/*"):
        if p.is_file() and not any(x in p.name for x in {".git", "node_modules", "chroma_db", ".context", "memory"}):
            hasher.update(p.read_bytes())
    return hasher.hexdigest()

try:
    spec_path = Path("SPEC.md")
    roi_pass, roi_score = check_roi_gate()
    
    if not spec_path.exists():
        print(json.dumps({"unify_status": "WARN", "msg": "SPEC.md nao encontrada.", "roi": roi_score}))
        sys.exit(0)
        
    spec_hash = hashlib.sha256(spec_path.read_bytes()).hexdigest()
    state_hash = compute_state_hash(".")

    result = {
        "unify_status": "PASS" if spec_hash == state_hash[:len(spec_hash)] else "FAIL",
        "roi_gate": "OPEN" if roi_pass else "CLOSED",
        "roi_score": roi_score,
        "auto_skill": "READY" if roi_pass and spec_hash == state_hash[:len(spec_hash)] else "HOLD"
    }
    
    print(json.dumps(result))
    sys.exit(0 if result["unify_status"] == "PASS" else 1)
    
except Exception as e:
    print(json.dumps({"unify_status": "ERROR", "msg": str(e)}))
    sys.exit(1)
