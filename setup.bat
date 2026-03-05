@echo off
REM ═══════════════════════════════════════════════════════════
REM  OSINT Live Tool — Windows Setup Script
REM  Installs all dependencies and configures API keys
REM  Run from Command Prompt: setup.bat
REM ═══════════════════════════════════════════════════════════
setlocal EnableDelayedExpansion

echo.
echo ═══════════════════════════════════════════════════════════
echo   OSINT Live Tool — Automated Setup (Windows)
echo   Ethical Open-Source Intelligence Research Platform
echo ═══════════════════════════════════════════════════════════
echo.

REM ── Step 1: Check Python ────────────────────────────────
echo [1/5] Checking Python installation...

python --version >nul 2>&1
if %errorlevel% neq 0 (
    python3 --version >nul 2>&1
    if %errorlevel% neq 0 (
        echo   X Python not found. Install Python 3.10+ from https://www.python.org/downloads/
        echo   Make sure to check "Add Python to PATH" during installation.
        pause
        exit /b 1
    )
    set PY=python3
) else (
    set PY=python
)

for /f "tokens=*" %%i in ('%PY% --version 2^>^&1') do set PY_VER=%%i
echo   OK Found: %PY_VER%

%PY% -m pip --version >nul 2>&1
if %errorlevel% neq 0 (
    echo   X pip not found. Run: %PY% -m ensurepip --upgrade
    pause
    exit /b 1
)
echo   OK pip available
echo.

REM ── Step 2: Install all packages ────────────────────────
echo [2/5] Installing all Python packages...
echo.

echo   Installing core dependencies...
%PY% -m pip install --upgrade pip --quiet 2>nul
%PY% -m pip install flask requests beautifulsoup4 colorama --quiet
echo   OK flask, requests, beautifulsoup4, colorama

echo   Installing LLM backends...
%PY% -m pip install anthropic --quiet
echo   OK anthropic (Claude SDK)
%PY% -m pip install openai --quiet
echo   OK openai (GPT SDK)
%PY% -m pip install ollama --quiet 2>nul
if %errorlevel% equ 0 (
    echo   OK ollama (local LLM SDK)
) else (
    echo   ~  ollama skipped (optional)
)

echo   Installing domain intelligence...
%PY% -m pip install python-whois --quiet
echo   OK python-whois

echo   Installing Shodan SDK...
%PY% -m pip install shodan --quiet
echo   OK shodan

echo.
echo   All packages installed.
echo.

REM ── Step 3: Verify imports ──────────────────────────────
echo [3/5] Verifying all modules import correctly...
echo.

%PY% -c "modules={'flask':'Flask','requests':'HTTP','bs4':'BeautifulSoup','colorama':'Colors','anthropic':'Claude SDK','openai':'OpenAI SDK','whois':'WHOIS','shodan':'Shodan'}; ok=0; fail=0; [exec('try:\n __import__(m)\n print(f\"  OK {m} - {d}\")\n ok+=1\nexcept:\n print(f\"  FAIL {m} - {d}\")\n fail+=1') for m,d in modules.items()]; print(f'\n  {ok} passed, {fail} failed')"

echo.

REM ── Step 4: Configure API Keys ─────────────────────────
echo [4/5] Configuring API Keys...
echo.
echo   Each key is optional except the LLM backend key.
echo   Press Enter to skip any key you don't have yet.
echo   Keys will be saved to env.bat for easy loading.
echo.

REM Initialize key variables
set "KEY_ANTHROPIC_API_KEY="
set "KEY_OPENAI_API_KEY="
set "KEY_NEWSAPI_KEY="
set "KEY_REDDIT_CLIENT_ID="
set "KEY_REDDIT_CLIENT_SECRET="
set "KEY_SHODAN_API_KEY="
set "KEY_DEEPL_API_KEY="

REM Load existing env.bat if present
if exist env.bat (
    echo   Found existing env.bat — loading current values...
    call env.bat >nul 2>&1
    if defined ANTHROPIC_API_KEY set "KEY_ANTHROPIC_API_KEY=%ANTHROPIC_API_KEY%"
    if defined OPENAI_API_KEY set "KEY_OPENAI_API_KEY=%OPENAI_API_KEY%"
    if defined NEWSAPI_KEY set "KEY_NEWSAPI_KEY=%NEWSAPI_KEY%"
    if defined REDDIT_CLIENT_ID set "KEY_REDDIT_CLIENT_ID=%REDDIT_CLIENT_ID%"
    if defined REDDIT_CLIENT_SECRET set "KEY_REDDIT_CLIENT_SECRET=%REDDIT_CLIENT_SECRET%"
    if defined SHODAN_API_KEY set "KEY_SHODAN_API_KEY=%SHODAN_API_KEY%"
    if defined DEEPL_API_KEY set "KEY_DEEPL_API_KEY=%DEEPL_API_KEY%"
    echo.
)

echo   --- LLM Backend (Intelligence Engine) ---
echo.

echo   [REQUIRED] Anthropic API Key (Claude — recommended)
echo     Sign up: https://console.anthropic.com/settings/keys
if defined KEY_ANTHROPIC_API_KEY (
    echo     Current: %KEY_ANTHROPIC_API_KEY:~0,10%...
    set /p "REPLACE=    Keep existing? [Y/n]: "
    if /i "!REPLACE!"=="n" (
        set /p "KEY_ANTHROPIC_API_KEY=    Enter new key: "
    )
) else (
    set /p "KEY_ANTHROPIC_API_KEY=    Enter key (Enter to skip): "
)
if defined KEY_ANTHROPIC_API_KEY (
    echo     OK Saved
) else (
    echo     WARNING: Missions will fail without this key!
)
echo.

echo   [optional] OpenAI API Key (GPT-4o — alternative backend)
echo     Sign up: https://platform.openai.com/api-keys
if defined KEY_OPENAI_API_KEY (
    echo     Current: %KEY_OPENAI_API_KEY:~0,10%...
    set /p "REPLACE=    Keep existing? [Y/n]: "
    if /i "!REPLACE!"=="n" (
        set /p "KEY_OPENAI_API_KEY=    Enter new key: "
    )
) else (
    set /p "KEY_OPENAI_API_KEY=    Enter key (Enter to skip): "
)
if defined KEY_OPENAI_API_KEY ( echo     OK Saved ) else ( echo     ~  Skipped — not needed if using Claude )
echo.

echo   --- Web Search and News ---
echo.

echo   [optional] NewsAPI.org Key (fallback: GDELT, free, no key)
echo     Sign up: https://newsapi.org/register
if defined KEY_NEWSAPI_KEY (
    echo     Current: %KEY_NEWSAPI_KEY:~0,10%...
    set /p "REPLACE=    Keep existing? [Y/n]: "
    if /i "!REPLACE!"=="n" (
        set /p "KEY_NEWSAPI_KEY=    Enter new key: "
    )
) else (
    set /p "KEY_NEWSAPI_KEY=    Enter key (Enter to skip): "
)
if defined KEY_NEWSAPI_KEY ( echo     OK Saved ) else ( echo     ~  Using GDELT free news database )
echo.

echo   --- Social Media ---
echo.

echo   [optional] Reddit App Client ID (fallback: public endpoint)
echo     Sign up: https://www.reddit.com/prefs/apps/ (create 'script' type app)
if defined KEY_REDDIT_CLIENT_ID (
    echo     Current: %KEY_REDDIT_CLIENT_ID:~0,10%...
    set /p "REPLACE=    Keep existing? [Y/n]: "
    if /i "!REPLACE!"=="n" (
        set /p "KEY_REDDIT_CLIENT_ID=    Enter new key: "
    )
) else (
    set /p "KEY_REDDIT_CLIENT_ID=    Enter key (Enter to skip): "
)
if defined KEY_REDDIT_CLIENT_ID ( echo     OK Saved ) else ( echo     ~  Using public Reddit endpoint )
echo.

echo   [optional] Reddit App Client Secret
if defined KEY_REDDIT_CLIENT_SECRET (
    echo     Current: %KEY_REDDIT_CLIENT_SECRET:~0,8%...
    set /p "REPLACE=    Keep existing? [Y/n]: "
    if /i "!REPLACE!"=="n" (
        set /p "KEY_REDDIT_CLIENT_SECRET=    Enter new key: "
    )
) else (
    set /p "KEY_REDDIT_CLIENT_SECRET=    Enter key (Enter to skip): "
)
if defined KEY_REDDIT_CLIENT_SECRET ( echo     OK Saved ) else ( echo     ~  Skipped )
echo.

echo   --- Domain and IP Intelligence ---
echo.

echo   [optional] Shodan API Key (passive IP/port intelligence)
echo     Sign up: https://account.shodan.io/ (free account includes API)
if defined KEY_SHODAN_API_KEY (
    echo     Current: %KEY_SHODAN_API_KEY:~0,10%...
    set /p "REPLACE=    Keep existing? [Y/n]: "
    if /i "!REPLACE!"=="n" (
        set /p "KEY_SHODAN_API_KEY=    Enter new key: "
    )
) else (
    set /p "KEY_SHODAN_API_KEY=    Enter key (Enter to skip): "
)
if defined KEY_SHODAN_API_KEY ( echo     OK Saved ) else ( echo     ~  Shodan tools unavailable without key )
echo.

echo   --- Translation ---
echo.

echo   [optional] DeepL API Key (best for Chinese — fallback: MyMemory free)
echo     Sign up: https://www.deepl.com/pro-api (free tier: 500k chars/month)
if defined KEY_DEEPL_API_KEY (
    echo     Current: %KEY_DEEPL_API_KEY:~0,10%...
    set /p "REPLACE=    Keep existing? [Y/n]: "
    if /i "!REPLACE!"=="n" (
        set /p "KEY_DEEPL_API_KEY=    Enter new key: "
    )
) else (
    set /p "KEY_DEEPL_API_KEY=    Enter key (Enter to skip): "
)
if defined KEY_DEEPL_API_KEY ( echo     OK Saved ) else ( echo     ~  Using MyMemory free translation )
echo.

REM ── Write env.bat ───────────────────────────────────────
echo   Writing env.bat...

(
    echo @echo off
    echo REM ═══════════════════════════════════════════════════════════
    echo REM  OSINT Live Tool — Environment Variables
    echo REM  Generated by setup.bat — DO NOT COMMIT TO VERSION CONTROL
    echo REM  Usage: call env.bat
    echo REM ═══════════════════════════════════════════════════════════
    echo.
    echo REM LLM Backend: anthropic ^| openai ^| ollama
    echo set LLM_BACKEND=anthropic
    echo.
    echo REM --- LLM API Keys ---
    if defined KEY_ANTHROPIC_API_KEY (
        echo set ANTHROPIC_API_KEY=%KEY_ANTHROPIC_API_KEY%
    ) else (
        echo REM set ANTHROPIC_API_KEY=
    )
    if defined KEY_OPENAI_API_KEY (
        echo set OPENAI_API_KEY=%KEY_OPENAI_API_KEY%
    ) else (
        echo REM set OPENAI_API_KEY=
    )
    echo.
    echo REM --- Data Source API Keys ---
    if defined KEY_NEWSAPI_KEY (
        echo set NEWSAPI_KEY=%KEY_NEWSAPI_KEY%
    ) else (
        echo REM set NEWSAPI_KEY=
    )
    if defined KEY_REDDIT_CLIENT_ID (
        echo set REDDIT_CLIENT_ID=%KEY_REDDIT_CLIENT_ID%
    ) else (
        echo REM set REDDIT_CLIENT_ID=
    )
    if defined KEY_REDDIT_CLIENT_SECRET (
        echo set REDDIT_CLIENT_SECRET=%KEY_REDDIT_CLIENT_SECRET%
    ) else (
        echo REM set REDDIT_CLIENT_SECRET=
    )
    if defined KEY_SHODAN_API_KEY (
        echo set SHODAN_API_KEY=%KEY_SHODAN_API_KEY%
    ) else (
        echo REM set SHODAN_API_KEY=
    )
    if defined KEY_DEEPL_API_KEY (
        echo set DEEPL_API_KEY=%KEY_DEEPL_API_KEY%
    ) else (
        echo REM set DEEPL_API_KEY=
    )
    echo.
    echo REM --- Agent Settings ---
    echo set REDDIT_USER_AGENT=OSINT-Live-Tool/1.0
    echo set MAX_STEPS=25
    echo set AGENT_VERBOSE=true
) > env.bat

echo   OK env.bat saved
echo.

REM Also add to .gitignore
if exist .gitignore (
    findstr /x "env.bat" .gitignore >nul 2>&1 || echo env.bat >> .gitignore
) else (
    echo env.bat > .gitignore
    echo .env >> .gitignore
)
echo   OK Added env.bat to .gitignore
echo.

REM ── Step 5: Summary ─────────────────────────────────────
echo [5/5] Configuration Summary
echo.
echo   Configured services:

if defined KEY_ANTHROPIC_API_KEY ( echo     OK Anthropic Claude ) else ( echo     X  Anthropic Claude — NOT SET )
if defined KEY_OPENAI_API_KEY ( echo     OK OpenAI GPT-4o ) else ( echo     ~  OpenAI — skipped, not needed if using Claude )
if defined KEY_NEWSAPI_KEY ( echo     OK NewsAPI.org ) else ( echo     ~  NewsAPI — using GDELT free fallback )
if defined KEY_REDDIT_CLIENT_ID ( echo     OK Reddit API ) else ( echo     ~  Reddit — using public endpoint )
if defined KEY_SHODAN_API_KEY ( echo     OK Shodan IP intel ) else ( echo     ~  Shodan — unavailable without key )
if defined KEY_DEEPL_API_KEY ( echo     OK DeepL translation ) else ( echo     ~  DeepL — using MyMemory free fallback )

echo.
echo   Always-free tools (no key needed):
echo     OK DuckDuckGo web search
echo     OK GDELT global news (100+ languages)
echo     OK crt.sh certificate transparency
echo     OK WHOIS domain registration
echo     OK DNS / reverse DNS
echo     OK MyMemory translation
echo     OK Cross-platform username search

echo.
echo ═══════════════════════════════════════════════════════════
echo   Setup complete!
echo ═══════════════════════════════════════════════════════════
echo.
echo   Quick start:
echo.
echo     call env.bat                              Load API keys
echo     %PY% main.py --web                        Web dashboard (localhost:8080)
echo     %PY% main.py                              CLI mode
echo     %PY% main.py -d "Investigate X"           Single mission
echo.
echo   Run "call env.bat" in every new Command Prompt window.
echo.

endlocal
pause
