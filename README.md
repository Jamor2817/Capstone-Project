# 🔍 OSINT Live Tool

**Ethical Open-Source Intelligence Research Platform**

An autonomous LLM agent system for conducting real-world OSINT investigations using publicly available data sources. Built on the OSINT Cyber Range v2.0 architecture (USNA Cyber Science AY26 Capstone), transitioned from sandbox to live internet operations.

> **⚠ Ethical Use Only** — This tool accesses only publicly available information. It is designed for legitimate OSINT research, academic study, and authorized intelligence analysis. Do not use for unauthorized surveillance or privacy violations.

---

## Architecture

```
┌──────────────────────────────────────────────────────────────────┐
│                     OSINT LIVE TOOL                               │
│                                                                   │
│  ┌──────────────┐    ┌──────────────┐    ┌────────────────────┐  │
│  │  LLM Backend  │◄──►│  Live Agent  │◄──►│ Live Tool Registry │  │
│  │  (Anthropic)  │    │  (Analyst)   │    │   (MCP-Inspired)   │  │
│  │               │    │              │    │                    │  │
│  │ • Claude      │    │ • SOP Phases │    │ WEB SEARCH & NEWS  │  │
│  │ • GPT-4o      │    │ • Neg. Const │    │ • web_search       │  │
│  │ • Ollama      │    │ • Human-Loop │    │ • news_search      │  │
│  └──────────────┘    │ • Source Attr │    │ • fetch_page       │  │
│                       └──────┬───────┘    │                    │  │
│                              │            │ SOCIAL MEDIA       │  │
│  ┌──────────────────┐       │            │ • reddit_search    │  │
│  │ Hallucination    │◄──────┘            │ • reddit_user      │  │
│  │ Guard            │                    │ • username_search   │  │
│  │                  │                    │                    │  │
│  │ L1: Source Track │                    │ DOMAIN & IP INTEL  │  │
│  │ L2: Cross-Ref    │                    │ • whois_lookup     │  │
│  │ L3: Consistency  │                    │ • cert_search      │  │
│  │ L4: Structural   │                    │ • shodan_host      │  │
│  │ L5: Confidence   │                    │ • dns_resolve      │  │
│  └──────────────────┘                    │                    │  │
│                                           │ TRANSLATION        │  │
│  ┌──────────┐  ┌──────────┐              │ • translate        │  │
│  │ CLI      │  │ Web UI   │              │ • detect_language  │  │
│  │ Terminal │  │ Dashboard│              └────────────────────┘  │
│  └──────────┘  └──────────┘                                      │
└──────────────────────────────────────────────────────────────────┘
```

---

## Key Innovation: Hallucination Guard

The primary challenge transitioning from sandbox to live operations is **loss of ground truth**. In the sandbox, every piece of data was known, so hallucinations could be detected with certainty. In live mode, we implement a 5-layer verification system:

| Layer | Name | Method |
|-------|------|--------|
| L1 | Source Tracking | Every claim must cite a real URL/source from tool results |
| L2 | Cross-Reference | Claims appearing in 2+ independent sources get "VERIFIED" |
| L3 | Consistency Check | Detect contradictions within collected evidence |
| L4 | Structural Validation | Verify reported entities actually appeared in tool results |
| L5 | Confidence Scoring | Tag every claim: VERIFIED / LIKELY / UNVERIFIED / FLAGGED |

### Hallucination Types Detected

| Code | Type | Description |
|------|------|-------------|
| H1 | FABRICATED_ENTITY | Agent reports an entity not in any tool result |
| H2 | FABRICATED_QUOTE | Agent attributes a statement to a source that doesn't contain it |
| H3 | UNSUPPORTED_LINK | Agent claims connection between entities not evidenced in data |
| H4 | SYNTAX_VIOLATION | Malformed tool call or fake tool output generation |
| H5 | STALE_INFERENCE | Claim contradicted by later evidence |

### Metrics (Compatible with Sandbox H_f)

The tool computes the same Hallucination Frequency metric from the original paper:

```
H_f = (Σ I(a_i ∈ E_invalid) / N) × 100
```

Plus a new **Report Confidence Score** based on claim verification:
```
Confidence = ((verified × 1.0 + likely × 0.7 + unverified × 0.3) / total_claims) × 100
```

---

## Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Set API Keys

```bash
# Required — LLM Backend
export ANTHROPIC_API_KEY=sk-ant-your-key-here

# Optional — Enhanced capabilities
export SHODAN_API_KEY=your-shodan-key          # IP intelligence
export NEWSAPI_KEY=your-newsapi-key            # News articles (GDELT is free fallback)
export DEEPL_API_KEY=your-deepl-key            # Translation (MyMemory is free fallback)
export REDDIT_CLIENT_ID=your-reddit-id         # Reddit API
export REDDIT_CLIENT_SECRET=your-reddit-secret # Reddit API
```

### 3. Run

```bash
# Interactive CLI
python main.py

# Web dashboard
python main.py --web

# Single mission
python main.py -d "Investigate organization X and their affiliations"

# Use local Ollama instead
python main.py --backend ollama
```

---

## Usage Modes

### CLI Mode (Interactive)
```
OSINT> Investigate SinoTech Solutions Ltd and their corporate affiliations

── Step 1/25 ─────────────────────────────────
  💭 REASONING: Starting with a broad web search to gather background...
  ⚡ ACTION: web_search | PARAMS: {"query": "SinoTech Solutions Ltd"}
  ✅ Status: 200 | Content: [web_search RESULT] ...

── Step 5/25 ─────────────────────────────────
  📋 LEAD SUGGESTIONS — Researcher Review Required
  [1] [PERSON] Wei Chen — Director at Bright Horizon
  [2] [ORG] Ocean Wave Digital — Social media management
  [3] [DOMAIN] sinotech-solutions.cn — Corporate domain

  ANALYST> 1,3
```

### Web Dashboard
Navigate to `http://localhost:8080` after running `python main.py --web`.

Features:
- Real-time mission progress via Server-Sent Events
- Live metrics display (H_f rate, confidence score)
- Confidence-tagged report viewer
- Past mission browser

---

## Tool Reference

### Web Search & News
| Tool | Source | API Key | Description |
|------|--------|---------|-------------|
| `web_search` | DuckDuckGo | None | General web search |
| `news_search` | GDELT / NewsAPI | Optional | News article search (100+ languages) |
| `fetch_page` | Direct HTTP | None | Fetch and parse any URL |

### Social Media
| Tool | Source | API Key | Description |
|------|--------|---------|-------------|
| `reddit_search` | Reddit | Optional | Search posts by keyword |
| `reddit_user` | Reddit | None | Public user profile |
| `username_search` | Multiple | None | Check username across platforms |

### Domain & IP Intelligence
| Tool | Source | API Key | Description |
|------|--------|---------|-------------|
| `whois_lookup` | WHOIS | None | Domain registration data |
| `cert_search` | crt.sh | None | Certificate Transparency / subdomains |
| `shodan_host` | Shodan | Required | Passive IP intelligence |
| `shodan_search` | Shodan | Required | Search hosts by criteria |
| `dns_resolve` | System DNS | None | Domain → IP resolution |
| `reverse_dns` | System DNS | None | IP → hostname lookup |

### Translation
| Tool | Source | API Key | Description |
|------|--------|---------|-------------|
| `translate` | DeepL / MyMemory | Optional | Translate text (ZH↔EN, RU, AR, etc.) |
| `detect_language` | Heuristic | None | Detect language of text |

---

## Report Output Format

Every mission produces a JSON log in `./mission_logs/` containing:

```json
{
  "mission_id": "mission_20260226_143000",
  "directive": "...",
  "backend": "AnthropicBackend(model=claude-sonnet-4-20250514)",
  "actions": [...],
  "final_report": "...",
  "tagged_report": "... [✓ VERIFIED] ... [⚠ FLAGGED] ...",
  "verification": {
    "total_claims": 24,
    "verified": 12,
    "likely": 8,
    "unverified": 3,
    "flagged": 1,
    "hallucination_rate": 4.17,
    "confidence_score": 72.5
  },
  "metrics": {
    "hallucination_frequency_pct": 6.67,
    "total_tool_calls": 15,
    "evidence_items_collected": 12,
    "unique_entities_tracked": 34
  }
}
```

---

## CCP Influence Operation Detection

This tool is specifically designed for investigating CCP-affiliated influence operations (as described in the capstone paper). Key capabilities:

- **Chinese-language source processing** via translate tool
- **Cross-platform identity resolution** via username_search
- **Domain infrastructure mapping** via WHOIS + crt.sh + Shodan
- **News/narrative analysis** via GDELT (covers Chinese state media)
- **Bot network indicators** via posting pattern analysis on Reddit

Example directives:
```
"Research Chinese state media presence on Reddit and identify coordinated accounts"
"Investigate domain infrastructure associated with known CCP front companies"
"Analyze Confucius Institute affiliations and their digital footprint"
```

---

## Extending the Tool

### Adding a New Tool

1. Create the API function in the appropriate `tools/*.py` module
2. Register it in `live_tool_registry.py`:

```python
self.register(LiveTool(
    name="my_new_tool",
    description="What it does (included in LLM prompt)",
    parameters={"param1": "Description of param1"},
    example='ACTION: my_new_tool | PARAMS: {"param1": "value"}',
    execute_fn=self._exec_my_tool,
    category="domain",
))
```

3. Add the execution wrapper that injects config/API keys
4. The agent will automatically see and use the new tool

### Switching LLM Backend

```bash
# Anthropic (default, recommended)
export LLM_BACKEND=anthropic
export ANTHROPIC_API_KEY=sk-ant-...

# OpenAI
export LLM_BACKEND=openai
export OPENAI_API_KEY=sk-...

# Local Ollama (air-gapped)
export LLM_BACKEND=ollama
# Requires: ollama serve + ollama pull qwen2.5:7b
```

---

## Project Heritage

This tool is the **Phase 1 → Phase 2 transition** described in the OSINT Cyber Range v2.0 documentation. It preserves:

- The 4-layer architecture (LLM Backend → Agent → Tool Registry → Data Sources)
- The MCP-inspired tool protocol (ACTION/PARAMS structured output)
- The Negative Constraint prompting strategy (prevents hallucinated outputs)
- The H_f hallucination frequency metric
- The modular backend system (Ollama / OpenAI / Anthropic)

And adds:
- Live API integration (replacing sandbox endpoints)
- Multi-layer Hallucination Guard (replacing ground truth comparison)
- Human-in-the-loop lead selection (replacing fully autonomous mode)
- Confidence-tagged reporting
- Translation capabilities for foreign-language sources
- Web dashboard interface

---

## License & Ethics

This tool is intended for **ethical OSINT research only**. All data sources are publicly available. Users are responsible for:

- Complying with local laws regarding data collection
- Respecting platform Terms of Service
- Not using this tool for harassment, stalking, or unauthorized surveillance
- Independently verifying findings before operational decisions
- Obtaining IRB approval if using for research involving human subjects

**United States Naval Academy — Cyber Science Department — AY26**
