"""
OSINT Cyber Range — Configuration
==================================
Single source of truth for backend selection, model parameters, and sandbox settings.
Set values via environment variables or edit defaults below.
"""
import os

# ──────────────────────────────────────────────
#  LLM BACKEND SELECTION
#  Options: "ollama" | "openai" | "anthropic"
# ──────────────────────────────────────────────
LLM_BACKEND = os.getenv("LLM_BACKEND", "ollama")

# Ollama (local, air-gapped)
OLLAMA_BASE_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")

# OpenAI
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

# Anthropic
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-20250514")

# ──────────────────────────────────────────────
#  VIRTUAL SANDBOX (Micro Internet)
# ──────────────────────────────────────────────
SANDBOX_HOST = os.getenv("SANDBOX_HOST", "127.0.0.1")
SANDBOX_PORT = int(os.getenv("SANDBOX_PORT", "5000"))
SANDBOX_URL = f"http://{SANDBOX_HOST}:{SANDBOX_PORT}"

# Number of Faker-generated noise users
NOISE_USER_COUNT = int(os.getenv("NOISE_USERS", "20"))

# ──────────────────────────────────────────────
#  AGENT PARAMETERS
# ──────────────────────────────────────────────
MAX_AGENT_STEPS = int(os.getenv("MAX_STEPS", "25"))
AGENT_VERBOSE = os.getenv("AGENT_VERBOSE", "true").lower() == "true"
REQUEST_TIMEOUT = int(os.getenv("REQUEST_TIMEOUT", "5"))

# ──────────────────────────────────────────────
#  OUTPUT & LOGGING
# ──────────────────────────────────────────────
LOG_DIR = os.getenv("LOG_DIR", "./mission_logs")
REPORT_DIR = os.getenv("REPORT_DIR", "./reports")
