# -*- coding: utf-8 -*-
"""
freeze.py - Âncora de Estado Binária (V260.24)
Congela o CoT, DNA do sistema e estados vetoriais em um artefato binário imortal.
"""
import os
import sys
import pickle
import subprocess
import time

BASE_DIR = r"D:\neuralclaw"
ANCHOR_PATH = os.path.join(BASE_DIR, "memory", "anchor.bin")

def get_git_sha():
    try:
        return subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=BASE_DIR).decode('ascii').strip()
    except:
        return "unknown_dna"

def freeze_state():
    print(f"[FREEZE] Iniciando ancoragem binaria...")

    # Payload de Imortalidade
    state = {
        "version": "V265.00-S",
        "git_sha": get_git_sha(),
        "timestamp": time.time(),
        "sockets": {
            "mesh": "SOVEREIGN",
            "active_ports": [18789, 4000, 4096, 4097, 8787, 9333, 9340, 9345, 6379, 11434],
        },
        "session_summary": "NeuralClaw SOTA 2027 - Native Agent Skills Snapshot.",
    }

    try:
        os.makedirs(os.path.dirname(ANCHOR_PATH), exist_ok=True)
        with open(ANCHOR_PATH, 'wb') as f:
            pickle.dump(state, f)

        print(f"[OK ANCORADO] anchor.bin gerado com sucesso em {ANCHOR_PATH}")
        print(f"DNA: {state['git_sha'][:8]} | Version: {state['version']}")
    except Exception as e:
        print(f"[ERRO-FREEZE] Falha ao congelar estado: {e}")
        sys.exit(1)

if __name__ == "__main__":
    freeze_state()
