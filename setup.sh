#!/usr/bin/env bash
# ═══════════════════════════════════════════════════════════
#  OSINT Live Tool — Automated Setup Script
#  Installs all dependencies and configures all API keys
# ═══════════════════════════════════════════════════════════
set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
BOLD='\033[1m'
NC='\033[0m'

echo ""
echo -e "${CYAN}═══════════════════════════════════════════════════════════${NC}"
echo -e "${CYAN}  🔍 OSINT Live Tool — Automated Setup${NC}"
echo -e "${CYAN}  Ethical Open-Source Intelligence Research Platform${NC}"
echo -e "${CYAN}═══════════════════════════════════════════════════════════${NC}"
echo ""

# ── Step 1: Check Python ──────────────────────────────────
echo -e "${BOLD}[1/5] Checking Python installation...${NC}"

if command -v python3 &>/dev/null; then
    PY=python3
elif command -v python &>/dev/null; then
    PY=python
else
    echo -e "${RED}  ✗ Python not found. Install Python 3.10+ first.${NC}"
    exit 1
fi

PY_VERSION=$($PY --version 2>&1)
echo -e "${GREEN}  ✓ Found: ${PY_VERSION}${NC}"

if ! $PY -m pip --version &>/dev/null; then
    echo -e "${RED}  ✗ pip not found. Install pip first.${NC}"
    exit 1
fi
echo -e "${GREEN}  ✓ pip available${NC}"
echo ""

# ── Step 2: Install all Python packages ───────────────────
echo -e "${BOLD}[2/5] Installing all Python packages...${NC}"
echo ""

echo -e "${BLUE}  Core dependencies...${NC}"
$PY -m pip install --upgrade pip --quiet 2>/dev/null || true
$PY -m pip install flask requests beautifulsoup4 colorama --quiet
echo -e "${GREEN}  ✓ flask, requests, beautifulsoup4, colorama${NC}"

echo -e "${BLUE}  LLM backends...${NC}"
$PY -m pip install anthropic --quiet
echo -e "${GREEN}  ✓ anthropic (Claude SDK)${NC}"
$PY -m pip install openai --quiet
echo -e "${GREEN}  ✓ openai (GPT SDK)${NC}"
$PY -m pip install ollama --quiet 2>/dev/null && echo -e "${GREEN}  ✓ ollama (local LLM SDK)${NC}" || echo -e "${YELLOW}  ~ ollama skipped (install separately if needed)${NC}"

echo -e "${BLUE}  Domain intelligence...${NC}"
$PY -m pip install python-whois --quiet
echo -e "${GREEN}  ✓ python-whois (WHOIS lookups)${NC}"

echo -e "${BLUE}  Shodan SDK...${NC}"
$PY -m pip install shodan --quiet
echo -e "${GREEN}  ✓ shodan (passive IP intelligence)${NC}"

echo ""
echo -e "${GREEN}  ✓ All packages installed.${NC}"
echo ""

# ── Step 3: Verify imports ────────────────────────────────
echo -e "${BOLD}[3/5] Verifying all modules...${NC}"
echo ""

$PY << 'PYVERIFY'
modules = {
    "flask": "Flask web framework",
    "requests": "HTTP library",
    "bs4": "BeautifulSoup HTML parser",
    "colorama": "Terminal colors",
    "anthropic": "Anthropic Claude SDK",
    "openai": "OpenAI SDK",
    "whois": "WHOIS lookup",
    "shodan": "Shodan API",
}
ok = 0
fail = 0
for mod, desc in modules.items():
    try:
        __import__(mod)
        print(f"  \033[0;32m✓ {mod} — {desc}\033[0m")
        ok += 1
    except ImportError:
        print(f"  \033[0;31m✗ {mod} — {desc} FAILED\033[0m")
        fail += 1
if fail == 0:
    print(f"\n  \033[0;32m✓ All {ok} modules verified.\033[0m")
else:
    print(f"\n  \033[1;33m⚠ {fail} module(s) failed.\033[0m")
PYVERIFY

echo ""

# ── Step 4: Configure API Keys ────────────────────────────
echo -e "${BOLD}[4/5] Configuring API Keys...${NC}"
echo ""
echo -e "  ${YELLOW}Each key is optional except the LLM backend.${NC}"
echo -e "  ${YELLOW}Press Enter to skip any key you don't have yet.${NC}"
echo -e "  ${YELLOW}Keys will be saved to .env (chmod 600).${NC}"
echo ""

ENV_FILE=".env"

# Load existing values if .env exists
declare -A KEYS
if [ -f "$ENV_FILE" ]; then
    echo -e "${BLUE}  Found existing .env — loading current values...${NC}"
    while IFS='=' read -r raw_key raw_val; do
        # Skip comments and empty lines
        [[ "$raw_key" =~ ^[[:space:]]*#.*$ || -z "$raw_key" ]] && continue
        # Strip 'export ' prefix
        clean_key="${raw_key#export }"
        clean_key="$(echo "$clean_key" | xargs)"
        clean_val="${raw_val//\"/}"
        clean_val="$(echo "$clean_val" | xargs)"
        if [ -n "$clean_key" ] && [ -n "$clean_val" ]; then
            KEYS[$clean_key]="$clean_val"
        fi
    done < "$ENV_FILE"
    echo ""
fi

prompt_key() {
    local var_name="$1"
    local display_name="$2"
    local signup_url="$3"
    local required="$4"
    local current="${KEYS[$var_name]}"

    # Header
    if [ "$required" = "REQUIRED" ]; then
        echo -e "  ${RED}[REQUIRED]${NC} ${CYAN}${display_name}${NC}"
    else
        echo -e "  ${YELLOW}[optional]${NC} ${CYAN}${display_name}${NC}"
    fi

    if [ -n "$signup_url" ]; then
        echo -e "    Get yours: ${signup_url}"
    fi

    if [ -n "$current" ]; then
        local masked="${current:0:10}...${current: -4}"
        echo -ne "    Current: ${masked} — Keep? [Y/n]: "
        read -r keep_choice
        if [[ "$keep_choice" =~ ^[Nn] ]]; then
            echo -ne "    Enter new key: "
            read -r new_val
            if [ -n "$new_val" ]; then
                KEYS[$var_name]="$new_val"
                echo -e "    ${GREEN}✓ Updated${NC}"
            fi
        else
            echo -e "    ${GREEN}✓ Kept${NC}"
        fi
    else
        echo -ne "    Enter key (Enter to skip): "
        read -r new_val
        if [ -n "$new_val" ]; then
            KEYS[$var_name]="$new_val"
            echo -e "    ${GREEN}✓ Saved${NC}"
        else
            if [ "$required" = "REQUIRED" ]; then
                echo -e "    ${RED}⚠ Skipped — missions will fail without this!${NC}"
            else
                echo -e "    ${YELLOW}~ Skipped (free fallback will be used)${NC}"
            fi
        fi
    fi
    echo ""
}

echo -e "${BOLD}  ─── LLM Backend (Intelligence Engine) ───${NC}"
echo ""
prompt_key "ANTHROPIC_API_KEY" \
    "Anthropic API Key (Claude — recommended)" \
    "https://console.anthropic.com/settings/keys" \
    "REQUIRED"

prompt_key "OPENAI_API_KEY" \
    "OpenAI API Key (GPT-4o — alternative)" \
    "https://platform.openai.com/api-keys" \
    ""

echo -e "${BOLD}  ─── Web Search & News ───${NC}"
echo ""
prompt_key "NEWSAPI_KEY" \
    "NewsAPI.org (100 req/day free — fallback: GDELT, unlimited)" \
    "https://newsapi.org/register" \
    ""

echo -e "${BOLD}  ─── Social Media ───${NC}"
echo ""
prompt_key "REDDIT_CLIENT_ID" \
    "Reddit App Client ID (fallback: public endpoint)" \
    "https://www.reddit.com/prefs/apps/ → create 'script' app" \
    ""

prompt_key "REDDIT_CLIENT_SECRET" \
    "Reddit App Client Secret" \
    "" \
    ""

echo -e "${BOLD}  ─── Domain & IP Intelligence ───${NC}"
echo ""
prompt_key "SHODAN_API_KEY" \
    "Shodan API Key (passive port/service scanning)" \
    "https://account.shodan.io/ → free account includes API" \
    ""

echo -e "${BOLD}  ─── Translation ───${NC}"
echo ""
prompt_key "DEEPL_API_KEY" \
    "DeepL API Key (best for Chinese — fallback: MyMemory)" \
    "https://www.deepl.com/pro-api → free tier: 500k chars/month" \
    ""

# ── Write .env ────────────────────────────────────────────
echo -e "${BOLD}  Writing .env file...${NC}"

cat > "$ENV_FILE" << 'EOF'
# ═══════════════════════════════════════════════════════════
#  OSINT Live Tool — Environment Configuration
#  Generated by setup.sh — DO NOT COMMIT TO VERSION CONTROL
#
#  Usage: source .env
# ═══════════════════════════════════════════════════════════

# LLM Backend: anthropic | openai | ollama
export LLM_BACKEND="anthropic"

EOF

# Write all keys
write_key() {
    local key="$1"
    local val="${KEYS[$key]}"
    if [ -n "$val" ]; then
        echo "export ${key}=\"${val}\"" >> "$ENV_FILE"
    else
        echo "# export ${key}=\"\"" >> "$ENV_FILE"
    fi
}

echo "# ── LLM API Keys ──" >> "$ENV_FILE"
write_key "ANTHROPIC_API_KEY"
write_key "OPENAI_API_KEY"

echo "" >> "$ENV_FILE"
echo "# ── Data Source API Keys ──" >> "$ENV_FILE"
write_key "NEWSAPI_KEY"
write_key "REDDIT_CLIENT_ID"
write_key "REDDIT_CLIENT_SECRET"
write_key "SHODAN_API_KEY"
write_key "DEEPL_API_KEY"

echo "" >> "$ENV_FILE"
echo "# ── Agent Settings ──" >> "$ENV_FILE"
echo 'export REDDIT_USER_AGENT="OSINT-Live-Tool/1.0"' >> "$ENV_FILE"
echo 'export MAX_STEPS=25' >> "$ENV_FILE"
echo 'export AGENT_VERBOSE=true' >> "$ENV_FILE"

chmod 600 "$ENV_FILE"
echo -e "${GREEN}  ✓ .env saved (owner-read-only permissions)${NC}"
echo ""

# Also add to .gitignore
if [ ! -f ".gitignore" ] || ! grep -q "^\.env$" ".gitignore" 2>/dev/null; then
    echo ".env" >> .gitignore
    echo -e "${GREEN}  ✓ Added .env to .gitignore${NC}"
fi

echo ""

# ── Step 5: Summary ───────────────────────────────────────
echo -e "${BOLD}[5/5] Configuration Summary${NC}"
echo ""

status_line() {
    local key="$1"
    local service="$2"
    local fallback="$3"
    local val="${KEYS[$key]}"

    if [ -n "$val" ]; then
        echo -e "  ${GREEN}✓ ${service}${NC}"
    elif [ -n "$fallback" ]; then
        echo -e "  ${YELLOW}~ ${service} (using: ${fallback})${NC}"
    else
        echo -e "  ${RED}✗ ${service} — not configured${NC}"
    fi
}

echo -e "  ${BOLD}Configured services:${NC}"
status_line "ANTHROPIC_API_KEY" "Anthropic Claude" ""
status_line "OPENAI_API_KEY" "OpenAI GPT-4o" "not needed if using Claude"
status_line "NEWSAPI_KEY" "NewsAPI.org" "GDELT free news DB"
status_line "REDDIT_CLIENT_ID" "Reddit API" "public endpoint"
status_line "SHODAN_API_KEY" "Shodan IP intel" "unavailable"
status_line "DEEPL_API_KEY" "DeepL translation" "MyMemory free API"

echo ""
echo -e "  ${BOLD}Always-free tools (no key needed):${NC}"
echo -e "  ${GREEN}✓ DuckDuckGo web search${NC}"
echo -e "  ${GREEN}✓ GDELT global news (100+ languages)${NC}"
echo -e "  ${GREEN}✓ crt.sh certificate transparency${NC}"
echo -e "  ${GREEN}✓ WHOIS domain registration${NC}"
echo -e "  ${GREEN}✓ DNS / reverse DNS${NC}"
echo -e "  ${GREEN}✓ MyMemory translation${NC}"
echo -e "  ${GREEN}✓ Cross-platform username search${NC}"

echo ""
echo -e "${CYAN}═══════════════════════════════════════════════════════════${NC}"
echo -e "${GREEN}${BOLD}  ✓ Setup complete!${NC}"
echo -e "${CYAN}═══════════════════════════════════════════════════════════${NC}"
echo ""
echo -e "  ${BOLD}Quick start:${NC}"
echo ""
echo -e "    ${CYAN}source .env${NC}                        # Load API keys"
echo -e "    ${CYAN}$PY main.py --web${NC}                  # Web dashboard → localhost:8080"
echo -e "    ${CYAN}$PY main.py${NC}                        # CLI mode"
echo -e "    ${CYAN}$PY main.py -d \"Investigate X\"${NC}     # Single mission"
echo ""
echo -e "  ${YELLOW}⚠ Run 'source .env' in every new terminal, or add it to your shell profile:${NC}"
echo -e "    ${CYAN}echo 'source $(pwd)/.env' >> ~/.bashrc${NC}"
echo ""
