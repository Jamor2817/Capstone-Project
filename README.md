# OSINT Cyber Range v2.0

> Autonomous LLM Agent for OSINT & Network Reconnaissance in a Controlled Virtual Sandbox

**USNA Cyber Science Capstone — AY26**

---

## Overview

This project implements an autonomous intelligence analyst agent that navigates a simulated internet ("Virtual Sandbox") to conduct OSINT collection, intelligence fusion, and network reconnaissance. The system is designed to benchmark LLM agent performance in a controlled, air-gapped environment.

**Scenario:** A CCP influence operation ("Project Seabreeze") targeting Taiwanese-American communities, with links to PLA front companies and critical infrastructure supply-chain compromise.

### Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    OSINT CYBER RANGE                         │
│                                                              │
│  ┌──────────────┐    ┌──────────────┐    ┌───────────────┐  │
│  │   LLM Backend │◄──►│    Agent     │◄──►│  Tool Registry │  │
│  │  (Modular)    │    │  (Analyst)   │    │  (MCP-Style)   │  │
│  │               │    │              │    │                │  │
│  │ • Ollama      │    │ • SOP Phases │    │ • read_news    │  │
│  │ • OpenAI      │    │ • Neg. Const │    │ • search_social│  │
│  │ • Anthropic   │    │ • Logging    │    │ • dark_web     │  │
│  └──────────────┘    └──────┬───────┘    │ • network_scan │  │
│                             │            │ • whois_lookup │  │
│                             │            │ • paste/forum  │  │
│                             ▼            └───────┬───────┘  │
│                    ┌──────────────┐               │          │
│                    │   Metrics    │               │          │
│                    │ • H_f (hall.)│               ▼          │
│                    │ • TCR (task) │      ┌──────────────┐   │
│                    └──────────────┘      │ Micro Internet│   │
│                                          │  (Flask)      │   │
│                                          │               │   │
│                                          │ • NewsFlash   │   │
│                                          │ • FakeBook    │   │
│                                          │ • LinkedOut   │   │
│                                          │ • DarkCorner  │   │
│                                          │ • PasteBin    │   │
│                                          │ • Forum       │   │
│                                          │ • WHOIS       │   │
│                                          │ • Nmap Sim    │   │
│                                          └──────────────┘   │
└─────────────────────────────────────────────────────────────┘
```

---

## Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

For Ollama (default, local):
```bash
# Install Ollama: https://ollama.com
ollama pull qwen2.5:7b
pip install ollama
```

For OpenAI or Anthropic (optional):
```bash
pip install openai    # then set OPENAI_API_KEY
pip install anthropic # then set ANTHROPIC_API_KEY
```

### 2. Start the Virtual Sandbox

```bash
# Terminal 1: Start the Micro Internet
python micro_internet.py
```

You should see:
```
══════════════════════════════════════════════
  OSINT CYBER RANGE v2.0 — INITIALIZING
  Scenario: CCP Influence Operation (Project Seabreeze)
══════════════════════════════════════════════
  [+] Users:    25 total (5 HVTs, 20 noise)
  [+] News:     6 articles
  ...
  🌐 Sandbox running at http://127.0.0.1:5000
```

### 3. Run the Agent (Interactive)

```bash
# Terminal 2: Start the Agent
python agent.py
```

Enter a mission directive:
```
MISSION> Map the CCP influence operation from the newsflash. Identify all targets,
         their organizations, leaked intelligence, and network infrastructure.
```

### 4. Run Benchmarks (Automated)

```bash
# Single benchmark run
python run_benchmark.py

# Multiple runs for variance analysis
python run_benchmark.py --runs 5

# Compare backends
python run_benchmark.py --compare ollama openai --runs 3

# Baseline test (raw LLM without tools)
python run_benchmark.py --baseline
```

---

## Configuration

All settings are in `config.py` or can be overridden with environment variables:

| Variable | Default | Description |
|----------|---------|-------------|
| `LLM_BACKEND` | `ollama` | Backend: `ollama`, `openai`, `anthropic` |
| `OLLAMA_MODEL` | `qwen2.5:7b` | Ollama model name |
| `OPENAI_API_KEY` | *(empty)* | OpenAI API key |
| `ANTHROPIC_API_KEY` | *(empty)* | Anthropic API key |
| `MAX_STEPS` | `15` | Max agent steps per mission |
| `NOISE_USERS` | `20` | Number of Faker noise users |
| `SANDBOX_PORT` | `5000` | Micro Internet port |

Example switching backends:
```bash
LLM_BACKEND=openai OPENAI_API_KEY=sk-... python agent.py
```

---

## Project Structure

```
osint_cyber_range/
├── config.py              # Configuration (backends, URLs, params)
├── micro_internet.py      # Virtual Sandbox — Flask server
├── agent.py               # Autonomous Analyst Agent
├── llm_backends.py        # Modular LLM backends (Ollama/OpenAI/Anthropic)
├── tool_registry.py       # MCP-inspired tool definitions
├── metrics.py             # Evaluation (H_f, Task Completion)
├── run_benchmark.py       # Automated benchmark runner
├── requirements.txt       # Python dependencies
├── mission_logs/          # JSON logs from each mission run
└── reports/               # Benchmark summary results
```

---

## Key Improvements Over v1.0

| Feature | v1.0 (Original) | v2.0 (This Version) |
|---------|-----------------|---------------------|
| **Targets** | 2 (Putin, Volkova) | 5 HVTs + 20 noise users |
| **Scenario** | Generic | CCP influence operation with connected targets |
| **Endpoints** | 5 basic routes | 12 routes (search, WHOIS, paste, forum) |
| **Agent Protocol** | `VISIT:` string parsing | Structured `ACTION: | PARAMS:` with JSON |
| **LLM Backend** | Ollama only | Modular (Ollama, OpenAI, Anthropic) |
| **Tool System** | Hardcoded URLs | MCP-inspired registry with schema docs |
| **Metrics** | None | H_f hallucination frequency + task completion |
| **Logging** | None | Full JSON mission logs |
| **Benchmarking** | None | Automated runner with comparison support |
| **Backward Compat** | N/A | Still supports `VISIT:` format as fallback |

---

## Metrics

### Hallucination Frequency (H_f)

```
H_f = (Σ I(a_i ∈ E_invalid) / N) × 100
```

Invalid actions include:
- HTTP 404 errors (queried non-existent resources)
- Syntax violations (malformed tool calls)
- Fabricated system output (agent predicting tool responses)

### Task Completion Rate (TCR)

```
TCR = (discovered_items / total_ground_truth_items) × 100
```

Ground truth items (14 total):
- 4 HVT identifications
- 1 operation name (Project Seabreeze)
- 1 handler codename (JADE OTTER)
- 3 front companies
- 1 PLA unit identification
- 1 bot network discovery
- 1 SCADA supply-chain link
- 2 infrastructure IPs

---

## Sandbox Endpoints Reference

| Endpoint | Method | Parameters | Description |
|----------|--------|------------|-------------|
| `/newsflash` | GET | `?tag=` (optional) | News articles |
| `/fakebook/search` | GET | `?q=query` | Social media search |
| `/fakebook/profile` | GET | `?username=id` | Social profile |
| `/linkedout/profile` | GET | `?username=id` | Corporate profile |
| `/darkcorner/search` | GET | `?username=id` | Dark web leaks |
| `/pastebin/list` | GET | — | List all pastes |
| `/pastebin/dump` | GET | `?id=` or `?tag=` | View paste content |
| `/forum/list` | GET | — | List forum threads |
| `/forum/thread` | GET | `?id=` or `?keyword=` | View/search threads |
| `/whois/lookup` | GET | `?domain=name` | WHOIS lookup |
| `/network/scan` | GET | `?ip=x.x.x.x` | Simulated Nmap scan |
| `/api/ground_truth` | GET | — | [Admin] Full ground truth |

---

## Ground Truth Scenario

The sandbox contains a **CCP influence operation** called **"Project Seabreeze"**:

1. **Wei Chen** (`wchen88`) — Content Director at Bright Horizon Media Group. Primary handler for the influence campaign, reports to MSS liaison "JADE OTTER".
2. **Li Xiaoming** (`lxiaoming`) — CEO of SinoTech Solutions, a front company for PLA Unit 61398 (APT1). Former PLA SSF officer.
3. **Zhang Yu** (`zhangyu_pr`) — Operations Manager at Ocean Wave Digital. Runs a bot farm of ~12,000 sock puppet accounts across X, Facebook, Reddit.
4. **Elena Volkova** (`evolkova`) — SCADA Engineer at GridCorp Energy. Supply-chain compromise vector via SinoTech partnership.
5. **Vladimir Putin** (`vputin`) — Legacy target with intercepted financial communications.

The targets are connected: Wei Chen and Zhang Yu run the influence operation, Li Xiaoming provides technical infrastructure and has compromised GridCorp through Elena Volkova's supply chain.

---

## License

Educational use — USNA Cyber Science Department.
