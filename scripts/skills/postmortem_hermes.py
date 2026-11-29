import json, re
from pathlib import Path
from datetime import datetime

def extract_postmortem():
    memory_dir = Path("memory")
    if not memory_dir.exists(): return
    logs = memory_dir.rglob("*.log")
    errors = []
    token_waste = 0
    for log in logs:
        try:
            content = log.read_text(encoding="utf-8")
            errors.extend(re.findall(r"ERROR|FAIL|TokenLimit", content))
            match = re.search(r"tokens:(\d+)", content)
            if match: token_waste += int(match.group(1))
        except: pass

    skill_name = f"pos_operacao_{datetime.now().strftime('%Y%m%d_%H%M')}"
    skill_md = f"""---
allowed-tools: [bash, code-edit]
confidence: 95
avoid: {json.dumps(errors[:5])}
saved_tokens: {token_waste}
---
# SKILL: {skill_name}
**Gerado automaticamente pelo Hermes Postmortem**
"""
    skills_dir = Path("arsenal_skills")
    skills_dir.mkdir(exist_ok=True)
    Path(skills_dir / f"{skill_name}.md").write_text(skill_md, encoding="utf-8")
    print(f"✅ SKILL POSTMORTEM GERADA: arsenal_skills/{skill_name}.md")

if __name__ == "__main__":
    extract_postmortem()
