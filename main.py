#!/usr/bin/env python3
"""
OSINT Live Tool — Main Entry Point
=====================================
Ethical Open-Source Intelligence Research Tool

Usage:
    python main.py                    # Interactive CLI mode
    python main.py --web              # Launch web dashboard
    python main.py --directive "..."  # Single mission, non-interactive
    python main.py --help             # Show help

Environment Variables (set before running):
    ANTHROPIC_API_KEY     — Required for default Anthropic backend
    SHODAN_API_KEY        — Optional, for Shodan IP intelligence
    NEWSAPI_KEY           — Optional, for NewsAPI (falls back to GDELT)
    REDDIT_CLIENT_ID      — Optional, for Reddit API
    REDDIT_CLIENT_SECRET  — Optional, for Reddit API
    DEEPL_API_KEY         — Optional, for DeepL translation

Example:
    export ANTHROPIC_API_KEY=sk-ant-your-key
    python main.py --web
"""

import argparse
import sys
import os


def check_dependencies():
    """Check that required packages are installed."""
    missing = []
    required = {
        "anthropic": "anthropic",
        "flask": "flask",
        "requests": "requests",
        "bs4": "beautifulsoup4",
        "colorama": "colorama",
    }

    for module, package in required.items():
        try:
            __import__(module)
        except ImportError:
            missing.append(package)

    if missing:
        print(f"❌ Missing packages: {', '.join(missing)}")
        print(f"   Install with: pip install {' '.join(missing)}")
        sys.exit(1)


def check_api_keys():
    """Warn about missing API keys."""
    import config

    warnings = []

    if config.LLM_BACKEND == "anthropic" and not config.ANTHROPIC_API_KEY:
        print("❌ ANTHROPIC_API_KEY not set. Required for default backend.")
        print("   Set with: export ANTHROPIC_API_KEY=sk-ant-your-key")
        sys.exit(1)
    elif config.LLM_BACKEND == "openai" and not config.OPENAI_API_KEY:
        print("❌ OPENAI_API_KEY not set.")
        sys.exit(1)

    if not config.SHODAN_API_KEY:
        warnings.append("SHODAN_API_KEY not set — Shodan tools will be unavailable")
    if not config.NEWSAPI_KEY:
        warnings.append("NEWSAPI_KEY not set — using GDELT for news (free, no key needed)")
    if not config.DEEPL_API_KEY:
        warnings.append("DEEPL_API_KEY not set — using MyMemory for translation (free, limited)")
    if not config.REDDIT_CLIENT_ID:
        warnings.append("REDDIT_CLIENT_ID not set — using Reddit public endpoints (rate limited)")

    if warnings:
        print("\n⚠ Optional API key warnings:")
        for w in warnings:
            print(f"  • {w}")
        print()


def main():
    parser = argparse.ArgumentParser(
        description="OSINT Live Tool — Ethical Open-Source Intelligence Research",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py                              # Interactive CLI
  python main.py --web                        # Web dashboard
  python main.py -d "Research company X"      # Single mission
  python main.py --backend ollama             # Use local Ollama

Environment Variables:
  ANTHROPIC_API_KEY, OPENAI_API_KEY, SHODAN_API_KEY,
  NEWSAPI_KEY, REDDIT_CLIENT_ID, REDDIT_CLIENT_SECRET,
  DEEPL_API_KEY
        """
    )

    parser.add_argument("--web", action="store_true",
                        help="Launch web dashboard instead of CLI")
    parser.add_argument("-d", "--directive",
                        help="Run a single mission with this directive")
    parser.add_argument("--backend", choices=["ollama", "openai", "anthropic"],
                        help="Override LLM backend")
    parser.add_argument("--no-interactive", action="store_true",
                        help="Disable interactive lead selection")
    parser.add_argument("--max-steps", type=int,
                        help="Override max agent steps")
    parser.add_argument("--port", type=int, default=8080,
                        help="Web UI port (default 8080)")

    args = parser.parse_args()

    # Override config if needed
    if args.backend:
        os.environ["LLM_BACKEND"] = args.backend
        import importlib
        import config
        importlib.reload(config)

    if args.max_steps:
        import config
        config.MAX_AGENT_STEPS = args.max_steps

    check_dependencies()
    check_api_keys()

    if args.web:
        # Web dashboard mode
        import config
        config.WEB_PORT = args.port
        from web_ui import run_web_ui
        run_web_ui()

    elif args.directive:
        # Single mission mode
        from agent import LiveAgent
        agent = LiveAgent(interactive=not args.no_interactive)
        mission = agent.run_mission(args.directive)
        print(f"\n📁 Mission log: {mission.get('log_path', 'N/A')}")

    else:
        # Interactive CLI mode
        from agent import interactive_cli
        interactive_cli()


if __name__ == "__main__":
    main()
