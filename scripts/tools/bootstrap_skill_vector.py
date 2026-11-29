# -*- coding: utf-8 -*-
"""
bootstrap_skill_vector.py - Ingestor de Legacy Skills p/ Malha Vetorial [V1.0]
Doutrina: Absolute Lean | Zero-Yapping
"""
import os
import sys

# Injeção de Path
BASE_DIR = r"D:\neuralclaw"
SKILLS_DIR = os.path.join(BASE_DIR, "arsenal_skills")
UTILS_DIR = os.path.join(BASE_DIR, "scripts", "utils")
sys.path.append(UTILS_DIR)

try:
    from semantic_diff import index_skill
except ImportError:
    sys.stderr.write("ERRO: semantic_diff.py não encontrado no path.\n")
    sys.exit(1)

def run_bootstrap():
    count = 0
    for skill_name in os.listdir(SKILLS_DIR):
        skill_path = os.path.join(SKILLS_DIR, skill_name)
        if os.path.isdir(skill_path):
            md_file = os.path.join(skill_path, "SKILL.md")
            if os.path.exists(md_file):
                with open(md_file, 'r', encoding='utf-8') as f:
                    content = f.read()

                metadata = {"source": "legacy_bootstrap", "file": skill_name}
                if index_skill(skill_name, content, metadata):
                    print(f"[OK INDEXED] {skill_name}")
                    count += 1
                else:
                    print(f"[ERROR FAILED] {skill_name}")
    print(f"\n*** BOOTSTRAP CONCLUÍDO: {count} SKILLS ASSIMILADAS ***")

if __name__ == "__main__":
    run_bootstrap()
