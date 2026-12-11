# 🦅 NeuralClaw

> **Distributed Multi-Agent Operating System & Sovereign LLM Mesh**  
> Architecture: SOTA 2027 | Runtime: Python 3.12+ (uv) | Zero-Cost Fallback Routing

NeuralClaw is a modular operating system designed for software engineering agents. It coordinates specialized agents across isolated Git worktrees, guarantees persistent causal memory via SQLite WAL, and routes background LLM queries at zero token cost using an intelligent multi-provider fallback mesh.

---

## ⚡ Key Capabilities

* **Persistent Causal Memory:** Eliminates agent amnesia across sessions using an SQLite WAL memory graph with automatic pruning (`scripts/core/memory_sweeper.py`).
* **Zero-Cost Background Routing (`/ECONOMICO`):** Routes reasoning and audit queries through free external cloud tiers (NVIDIA NIM 550B/30B, Gemini API) and local Ollama, falling back automatically if an endpoint is throttled.
* **Always-On Mobile PWA Bridge (`https://<LAN_IP>:9340`):** Secure local reverse proxy with TLS 1.3, dynamic WebSocket tunneling, and CSRF token injection for complete mobile IDE control without third-party cloud apps (`pair-mobile.ps1` & `scripts/bridge/`).
* **Isolated Git Worktrees:** Enables concurrent sub-agents to operate in isolated physical branches without file collisions or merge races (`scripts/core/worktree_manager.py`).
* **Zero-Leakage Security Gate:** Pre-push interceptor (`scripts/verification/pre_push_gate.py`) that strictly scans diffs and blocks API keys, private certificates, and local credentials before anything leaves the machine.
* **In-Memory Agent State Buffer:** Sub-millisecond transient state sharing across local processes powered by Redis (`scripts/core/services/agent_state_buffer.py`).

---

## 🌐 Local Service Mesh Architecture

When running locally, NeuralClaw connects through dedicated background sockets:

| Socket | Service | Purpose |
| :--- | :--- | :--- |
| `:4000` | **LiteLLM Hub** | OpenAI-compatible router with semantic caching and multi-tier fallbacks |
| `:4097` | **NeuralClaw Daemon** | FastAPI system gateway, orchestrator, and memory bus |
| `:6379` | **Redis Cache** | IPC state buffer, rate-limiting, and temporary agent memory |
| `:8787` | **Dashboard** | Local visual telemetry and causal graph monitoring |
| `:9333` | **Watchdog / CDP** | Electron Chrome DevTools bridge and session telemetry |
| `:9340` | **Mobile PWA Bridge** | Local TLS 1.3 HTTPS gateway for mobile browser pairing |
| `:11434`| **Ollama Local** | Offline fallback embeddings and vector storage |

---

## 📂 Repository Layout

```
neuralclaw/
├── .agent/              # Custom subagents (.agent/agents/)
├── .agents/skills/      # Native Agent Skills (/acordar, /pulso, /economico, /selar, /salvar, /purga)
├── config/              # Router configs (litellm_config.yaml) and environment settings
├── database/            # Local SQLite schema definitions and WAL storage
├── docs/                # Architecture specification (NEURAL-TREE.md) and tool manifesto (TOOLS.md)
├── memory/              # Physical session anchors and postmortem metrics
├── public/              # Lightweight dashboard UI (causal-dashboard.html + Cytoscape)
├── scripts/
│   ├── bridge/          # Mobile PWA HTTPS bridge, port detector, and radio telemetries
│   ├── core/            # Gateway, agent orchestrator, worktree engine, and memory sweeper
│   ├── tools/           # /ECONOMICO dual engine and diagnostic CLI tools
│   ├── utils/           # Encoders, sanitizers, and session loggers
│   └── verification/    # Static pre-push gates and syntax checkers
├── security/            # Sandbox path boundaries (PathGuard) and local vault policies
├── tests/               # Core integration and adversarial scenario test suites
├── pair-mobile.ps1      # PowerShell management CLI for the Always-On mobile bridge
├── DRAGON.md            # SOTA prompt executor contract and agent roles
├── pyproject.toml       # Modern Python dependency manifest
└── README.md            # System documentation and setup guide
```

---

## 🚀 Quickstart

### 1. Requirements
* **Python 3.12+**
* [uv](https://github.com/astral-sh/uv) (recommended) or standard `pip`
* Git 2.40+

### 2. Installation
```bash
# Clone the repository
git clone https://github.com/magonissin/neuralclaw.git
cd neuralclaw

# Install dependencies deterministically
uv sync
```

### 3. Environment Configuration
Create a `.env` file in the root directory (this file is strictly ignored by Git):
```env
# NVIDIA NIM (Free Cloud Inference)
NVIDIA_API_KEY=nvapi-...

# Gemini API
GEMINI_API_KEY=...

# OpenRouter (Optional Backup)
OPENROUTER_API_KEY=sk-or-v1-...
```

### 4. Running the Self-Test
Verify that all system components and syntax gates are operational:
```bash
python scripts/verification/pre_push_gate.py
```

### 5. Mobile PWA Pairing
To access the IDE interface from any phone or tablet on the same local Wi-Fi:
```powershell
.\pair-mobile.ps1
```
Follow the displayed terminal QR code or direct HTTPS URL (`https://<LAN_IP>:9340`).

---

## 🎮 Agent Skills

Agents operate through native Agent Skills located in `.agents/skills/`:

* `/acordar`: Probes socket connectivity and loads recent context.
* `/pulso`: Read-only health pulse across all local daemons and ports.
* `/economico`: Dispatches external dual-engine queries at $0.00 cost.
* `/selar`: Condenses causal memory, generates session postmortems, and freezes state anchors.
* `/salvar`: Executes pre-push security verification gates and commits clean code.
* `/purga`: Safely cleans `.tmp/` and Python cache artifacts with `-WhatIf` preview.

---

## 📄 License & Attribution

Open Architecture Blueprint © 2026-2027 NeuralClaw Core Architecture.  
Designed for autonomous multi-agent software engineering.
