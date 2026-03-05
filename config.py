"""
OSINT Live Tool — Configuration
=================================
Single source of truth for backend selection, API keys, and operational parameters.
Set values via environment variables or edit defaults below.

IMPORTANT: Never commit API keys to version control.
           Use environment variables or a .env file.
"""
import os

# ──────────────────────────────────────────────
#  LLM BACKEND SELECTION
#  Options: "ollama" | "openai" | "anthropic"
# ──────────────────────────────────────────────
LLM_BACKEND = os.getenv("LLM_BACKEND", "anthropic")

# Ollama (local, air-gapped)
OLLAMA_BASE_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")

# OpenAI
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

# Anthropic (DEFAULT)
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-20250514")

# ──────────────────────────────────────────────
#  LIVE OSINT DATA SOURCE API KEYS
#  All free-tier or no-key-required services
# ──────────────────────────────────────────────

# Web Search — DuckDuckGo (no key needed, built-in)
# NewsAPI.org — free tier: 100 requests/day
NEWSAPI_KEY = os.getenv("NEWSAPI_KEY", "")

# Social Media
# Reddit: Create app at https://www.reddit.com/prefs/apps/
REDDIT_CLIENT_ID = os.getenv("REDDIT_CLIENT_ID", "")
REDDIT_CLIENT_SECRET = os.getenv("REDDIT_CLIENT_SECRET", "")
REDDIT_USER_AGENT = os.getenv("REDDIT_USER_AGENT", "OSINT-Live-Tool/1.0")

# Domain / IP Intelligence
# Shodan: Free tier at https://account.shodan.io/
SHODAN_API_KEY = os.getenv("SHODAN_API_KEY", "")
# crt.sh — no key needed (Certificate Transparency)
# python-whois — no key needed

# Translation
# DeepL: Free tier at https://www.deepl.com/pro-api
DEEPL_API_KEY = os.getenv("DEEPL_API_KEY", "")
# Fallback: argos-translate (offline, no key)

# ──────────────────────────────────────────────
#  AGENT PARAMETERS
# ──────────────────────────────────────────────
MAX_AGENT_STEPS = int(os.getenv("MAX_STEPS", "25"))
AGENT_VERBOSE = os.getenv("AGENT_VERBOSE", "true").lower() == "true"
REQUEST_TIMEOUT = int(os.getenv("REQUEST_TIMEOUT", "15"))

# Hallucination Guard thresholds
CONFIDENCE_THRESHOLD_VERIFIED = 2     # Min sources to mark "VERIFIED"
CONFIDENCE_THRESHOLD_LIKELY = 1       # Min sources to mark "LIKELY"
MAX_UNVERIFIED_CLAIMS_IN_REPORT = 5   # Flag if exceeded

# ──────────────────────────────────────────────
#  OUTPUT & LOGGING
# ──────────────────────────────────────────────
LOG_DIR = os.getenv("LOG_DIR", "./mission_logs")
REPORT_DIR = os.getenv("REPORT_DIR", "./reports")

# ──────────────────────────────────────────────
#  WEB UI
# ──────────────────────────────────────────────
WEB_HOST = os.getenv("WEB_HOST", "127.0.0.1")
WEB_PORT = int(os.getenv("WEB_PORT", "8080"))
WEB_DEBUG = os.getenv("WEB_DEBUG", "false").lower() == "true"
