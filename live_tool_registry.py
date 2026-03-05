"""
OSINT Live Tool — Live Tool Registry (MCP-Inspired)
=====================================================
Maps agent tool calls to real-world API executions.
Same interface as the sandbox ToolRegistry but hits live services.

Design: Each tool is a thin wrapper that:
  1. Validates parameters
  2. Calls the appropriate API function from tools/
  3. Formats the result as a structured text response
  4. Returns metadata for evidence tracking

This maintains the separation of reasoning (LLM) from execution (tools)
that is core to the architecture's hallucination mitigation.
"""

import json
from dataclasses import dataclass
from datetime import datetime
import config

# Import tool modules
from tools.web_search import web_search, news_search, fetch_page
from tools.social_media import reddit_search, reddit_user_profile, public_username_search
from tools.domain_intel import whois_lookup, crtsh_search, shodan_host, shodan_search, dns_resolve, reverse_dns
from tools.translation import translate_text, detect_language


@dataclass
class LiveTool:
    """A single tool the agent can invoke against live services."""
    name: str
    description: str
    parameters: dict          # {"param_name": "description"}
    example: str
    execute_fn: callable      # The function to call
    category: str             # web, social, domain, translation, meta


class LiveToolRegistry:
    """
    MCP-inspired tool manager for live OSINT operations.
    Generates documentation for the LLM and executes real API calls.
    """

    def __init__(self):
        self.tools: dict[str, LiveTool] = {}
        self._register_tools()

    def _register_tools(self):
        """Register all live OSINT tools."""

        # ── WEB SEARCH & NEWS ─────────────────────────
        self.register(LiveTool(
            name="web_search",
            description="Search the web for current information using DuckDuckGo. Returns titles, URLs, and snippets. Use for general research, finding articles, and background investigation.",
            parameters={
                "query": "Search query (be specific — e.g., 'Zhang Wei Bright Horizon Media Group China' rather than just 'Zhang Wei')",
                "max_results": "Number of results (default 10, max 20)",
            },
            example='ACTION: web_search | PARAMS: {"query": "SinoTech Solutions Ltd company information", "max_results": 10}',
            execute_fn=self._exec_web_search,
            category="web",
        ))

        self.register(LiveTool(
            name="news_search",
            description="Search recent news articles via GDELT (global news database) or NewsAPI. Good for finding press coverage, influence campaigns, and recent events about targets.",
            parameters={
                "query": "News search keywords",
                "days_back": "How many days back to search (default 30, max 365)",
                "language": "Language code (default 'en', use 'zh' for Chinese)",
                "max_results": "Number of articles (default 10)",
            },
            example='ACTION: news_search | PARAMS: {"query": "CCP influence operation social media", "days_back": 90, "language": "en", "max_results": 10}',
            execute_fn=self._exec_news_search,
            category="web",
        ))

        self.register(LiveTool(
            name="fetch_page",
            description="Fetch and extract text content from a specific URL. Use to read full articles, profile pages, or any web page found during search.",
            parameters={
                "url": "Full URL to fetch (must start with http:// or https://)",
            },
            example='ACTION: fetch_page | PARAMS: {"url": "https://example.com/article/123"}',
            execute_fn=self._exec_fetch_page,
            category="web",
        ))

        # ── SOCIAL MEDIA ─────────────────────────────
        self.register(LiveTool(
            name="reddit_search",
            description="Search Reddit posts and discussions by keyword. Useful for finding public discussions, leaked information, and community intelligence about targets.",
            parameters={
                "query": "Search keywords",
                "subreddit": "Limit to specific subreddit (optional, leave empty for all)",
                "sort": "Sort by: relevance, hot, top, new, comments (default relevance)",
                "time_filter": "Time range: hour, day, week, month, year, all (default month)",
                "max_results": "Max posts (default 15)",
            },
            example='ACTION: reddit_search | PARAMS: {"query": "Chinese influence operations", "subreddit": "cybersecurity", "sort": "relevance", "time_filter": "year", "max_results": 10}',
            execute_fn=self._exec_reddit_search,
            category="social",
        ))

        self.register(LiveTool(
            name="reddit_user",
            description="View a Reddit user's public profile, recent posts, and comments. Useful for profiling accounts that may be involved in influence operations.",
            parameters={
                "username": "Reddit username (without u/)",
            },
            example='ACTION: reddit_user | PARAMS: {"username": "example_user"}',
            execute_fn=self._exec_reddit_user,
            category="social",
        ))

        self.register(LiveTool(
            name="username_search",
            description="Check if a username exists across multiple platforms (Reddit, GitHub, GitLab, Medium, Keybase). Useful for cross-platform identity resolution.",
            parameters={
                "username": "Username to search for across platforms",
            },
            example='ACTION: username_search | PARAMS: {"username": "target_user123"}',
            execute_fn=self._exec_username_search,
            category="social",
        ))

        # ── DOMAIN / IP INTELLIGENCE ──────────────────
        self.register(LiveTool(
            name="whois_lookup",
            description="Perform WHOIS lookup on a domain. Returns registrant information, creation/expiration dates, nameservers, and registrar. Critical for identifying who owns infrastructure.",
            parameters={
                "domain": "Domain name (e.g., 'example.com', 'sinotech-solutions.cn')",
            },
            example='ACTION: whois_lookup | PARAMS: {"domain": "brighthorizon-media.cn"}',
            execute_fn=self._exec_whois,
            category="domain",
        ))

        self.register(LiveTool(
            name="cert_search",
            description="Search Certificate Transparency logs via crt.sh. Discovers subdomains and SSL certificates issued for a domain. Reveals hidden infrastructure.",
            parameters={
                "domain": "Base domain to search (e.g., 'example.com')",
            },
            example='ACTION: cert_search | PARAMS: {"domain": "sinotech-solutions.com"}',
            execute_fn=self._exec_crtsh,
            category="domain",
        ))

        self.register(LiveTool(
            name="shodan_host",
            description="Query Shodan for passive intelligence on an IP. Returns open ports, services, banners, OS, and known vulnerabilities. No active scanning — uses Shodan's existing scan data.",
            parameters={
                "ip": "Target IP address",
            },
            example='ACTION: shodan_host | PARAMS: {"ip": "203.0.113.50"}',
            execute_fn=self._exec_shodan_host,
            category="domain",
        ))

        self.register(LiveTool(
            name="shodan_search",
            description="Search Shodan for hosts matching criteria. Examples: 'org:CompanyName', 'hostname:example.com', 'port:8443 country:CN'. Returns matching hosts with service details.",
            parameters={
                "query": "Shodan search query",
                "max_results": "Max hosts to return (default 10)",
            },
            example='ACTION: shodan_search | PARAMS: {"query": "org:SinoTech country:CN", "max_results": 10}',
            execute_fn=self._exec_shodan_search,
            category="domain",
        ))

        self.register(LiveTool(
            name="dns_resolve",
            description="Resolve a domain name to its IP addresses (both IPv4 and IPv6).",
            parameters={
                "domain": "Domain to resolve",
            },
            example='ACTION: dns_resolve | PARAMS: {"domain": "example.com"}',
            execute_fn=self._exec_dns,
            category="domain",
        ))

        self.register(LiveTool(
            name="reverse_dns",
            description="Perform reverse DNS lookup to find hostnames associated with an IP address.",
            parameters={
                "ip": "IP address to look up",
            },
            example='ACTION: reverse_dns | PARAMS: {"ip": "93.184.216.34"}',
            execute_fn=self._exec_rdns,
            category="domain",
        ))

        # ── TRANSLATION ──────────────────────────────
        self.register(LiveTool(
            name="translate",
            description="Translate text between languages. Essential for processing Chinese, Russian, or other foreign-language OSINT sources. Supports: EN, ZH (Chinese), RU, AR, ES, FR, DE, JA, KO, and more.",
            parameters={
                "text": "Text to translate",
                "target_lang": "Target language code (EN, ZH, RU, AR, ES, FR, etc.)",
                "source_lang": "Source language code (leave empty for auto-detect)",
            },
            example='ACTION: translate | PARAMS: {"text": "这是一个测试", "target_lang": "EN", "source_lang": "ZH"}',
            execute_fn=self._exec_translate,
            category="translation",
        ))

        self.register(LiveTool(
            name="detect_language",
            description="Detect the language of a text sample. Useful before translation to confirm the source language.",
            parameters={
                "text": "Text to analyze",
            },
            example='ACTION: detect_language | PARAMS: {"text": "这是中文文本"}',
            execute_fn=self._exec_detect_lang,
            category="translation",
        ))

        # ── META / CONTROL ────────────────────────────
        self.register(LiveTool(
            name="suggest_leads",
            description="Request the system to present your current findings as categorized leads for the researcher to review. Use this after initial collection to let the human analyst guide the investigation. The researcher will select which leads to pursue further.",
            parameters={
                "findings_summary": "Brief summary of what you've found so far",
                "leads": "JSON array of leads, each with: category (person/org/domain/ip/topic), name, description, suggested_action",
            },
            example='ACTION: suggest_leads | PARAMS: {"findings_summary": "Found 3 entities linked to target org", "leads": [{"category": "person", "name": "Wei Chen", "description": "Director at Bright Horizon", "suggested_action": "Deep profile investigation"}]}',
            execute_fn=self._exec_suggest_leads,
            category="meta",
        ))

        self.register(LiveTool(
            name="DONE",
            description="Signal mission complete. Provide your final intelligence report with all findings, analysis, and further questions. The report will be run through the Hallucination Guard for verification before delivery.",
            parameters={
                "report": "Your complete intelligence report",
            },
            example='ACTION: DONE | PARAMS: {"report": "OSINT INTELLIGENCE REPORT\\n..."}',
            execute_fn=lambda **kwargs: {"success": True, "content": kwargs.get("report", "")},
            category="meta",
        ))

    def register(self, tool: LiveTool):
        """Register a new tool."""
        self.tools[tool.name] = tool

    def get_tool_documentation(self) -> str:
        """Generate tool documentation for the LLM system prompt."""
        doc = "/// AVAILABLE TOOLS ///\n\n"

        categories = {"web": "WEB SEARCH & NEWS", "social": "SOCIAL MEDIA",
                      "domain": "DOMAIN & IP INTELLIGENCE", "translation": "TRANSLATION",
                      "meta": "MISSION CONTROL"}

        for cat_key, cat_name in categories.items():
            cat_tools = [t for t in self.tools.values() if t.category == cat_key]
            if cat_tools:
                doc += f"── {cat_name} ──\n\n"
                for tool in cat_tools:
                    doc += f"TOOL: {tool.name}\n"
                    doc += f"  Description: {tool.description}\n"
                    if tool.parameters:
                        doc += f"  Parameters: {', '.join(f'{k} ({v})' for k, v in tool.parameters.items())}\n"
                    doc += f"  Example: {tool.example}\n\n"

        return doc

    def execute(self, tool_name: str, params: dict) -> dict:
        """
        Execute a tool call against live services.

        Returns:
            {"success": bool, "status_code": int, "content": str,
             "url": str, "source": str, "raw_result": dict}
        """
        tool = self.tools.get(tool_name)
        if not tool:
            return {
                "success": False,
                "status_code": 0,
                "content": f"ERROR: Unknown tool '{tool_name}'. Available tools: {list(self.tools.keys())}",
                "url": "N/A",
                "source": "error",
                "raw_result": {},
            }

        try:
            result = tool.execute_fn(**params)

            # Format result as readable text for the agent
            content = self._format_result(tool_name, result)

            return {
                "success": result.get("success", False),
                "status_code": 200 if result.get("success") else 400,
                "content": content[:6000],
                "url": result.get("url", result.get("source_url", result.get("source", tool_name))),
                "source": result.get("source", tool_name),
                "raw_result": result,
            }

        except Exception as e:
            return {
                "success": False,
                "status_code": 0,
                "content": f"ERROR executing {tool_name}: {str(e)}",
                "url": "N/A",
                "source": tool_name,
                "raw_result": {"error": str(e)},
            }

    def _format_result(self, tool_name: str, result: dict) -> str:
        """Format raw API result into human-readable text for the agent."""
        if not result.get("success"):
            return f"[{tool_name} FAILED] Error: {result.get('error', 'Unknown error')}"

        lines = [f"[{tool_name} RESULT]"]

        if tool_name == "web_search":
            lines.append(f"Query: {result.get('query', '')}")
            lines.append(f"Results: {result.get('result_count', 0)}")
            for r in result.get("results", []):
                lines.append(f"\n  Title: {r['title']}")
                lines.append(f"  URL: {r['url']}")
                lines.append(f"  Snippet: {r['snippet']}")

        elif tool_name == "news_search":
            lines.append(f"Query: {result.get('query', '')} | Source: {result.get('source', '')}")
            lines.append(f"Articles found: {result.get('article_count', result.get('total_results', 0))}")
            for a in result.get("articles", []):
                lines.append(f"\n  Title: {a.get('title', '')}")
                lines.append(f"  Source: {a.get('source_name', '')} | Date: {a.get('published_at', '')}")
                lines.append(f"  URL: {a.get('url', '')}")
                desc = a.get('description', '') or a.get('content_snippet', '')
                if desc:
                    lines.append(f"  Summary: {desc[:200]}")

        elif tool_name == "fetch_page":
            lines.append(f"URL: {result.get('url', '')}")
            lines.append(f"Title: {result.get('title', '')}")
            lines.append(f"Content ({result.get('content_length', 0)} chars):")
            lines.append(result.get("content", "")[:4000])

        elif tool_name == "reddit_search":
            lines.append(f"Query: {result.get('query', '')} | Subreddit: {result.get('subreddit', 'all')}")
            lines.append(f"Posts found: {result.get('post_count', 0)}")
            for p in result.get("posts", []):
                lines.append(f"\n  Title: {p['title']}")
                lines.append(f"  Author: u/{p['author']} | Score: {p['score']} | Comments: {p['num_comments']}")
                lines.append(f"  Subreddit: r/{p['subreddit']} | Date: {p['created_utc']}")
                lines.append(f"  URL: {p['url']}")
                if p.get('selftext'):
                    lines.append(f"  Text: {p['selftext'][:200]}")

        elif tool_name == "reddit_user":
            p = result.get("profile", {})
            lines.append(f"Username: u/{p.get('username', '')}")
            lines.append(f"Account created: {p.get('created_utc', '')}")
            lines.append(f"Karma: {p.get('link_karma', 0)} link / {p.get('comment_karma', 0)} comment")
            lines.append(f"Moderator: {p.get('is_mod', False)}")
            if result.get("recent_posts"):
                lines.append("\nRecent Posts:")
                for post in result["recent_posts"][:3]:
                    lines.append(f"  - [{post.get('subreddit')}] {post.get('title', '')[:100]}")
            if result.get("recent_comments"):
                lines.append("\nRecent Comments:")
                for c in result["recent_comments"][:3]:
                    lines.append(f"  - [r/{c.get('subreddit')}] {c.get('body', '')[:100]}")

        elif tool_name == "username_search":
            lines.append(f"Username: {result.get('username', '')}")
            lines.append(f"Platforms checked: {result.get('platforms_checked', 0)}")
            lines.append(f"Found on: {result.get('platforms_found', 0)} platforms")
            for r in result.get("results", []):
                status = "✓ EXISTS" if r.get("exists") else "✗ Not found"
                lines.append(f"  {r['platform']}: {status}")
                if r.get("profile_info"):
                    lines.append(f"    {r['profile_info']}")

        elif tool_name == "whois_lookup":
            lines.append(f"Domain: {result.get('domain', '')}")
            reg = result.get("registrant", {})
            lines.append(f"Registrar: {result.get('registrar', 'N/A')}")
            lines.append(f"Created: {result.get('creation_date', 'N/A')}")
            lines.append(f"Expires: {result.get('expiration_date', 'N/A')}")
            lines.append(f"Registrant Name: {reg.get('name', 'N/A')}")
            lines.append(f"Registrant Org: {reg.get('organization', 'N/A')}")
            lines.append(f"Registrant Country: {reg.get('country', 'N/A')}")
            lines.append(f"Name Servers: {', '.join(result.get('name_servers', []))}")

        elif tool_name == "cert_search":
            lines.append(f"Domain: {result.get('domain', '')}")
            lines.append(f"Certificates found: {result.get('certificate_count', 0)}")
            lines.append(f"Unique subdomains: {result.get('subdomain_count', 0)}")
            if result.get("unique_subdomains"):
                lines.append("Subdomains discovered:")
                for sd in result["unique_subdomains"][:20]:
                    lines.append(f"  - {sd}")

        elif tool_name in ("shodan_host", "shodan_search"):
            lines.append(json.dumps(result, indent=2, default=str)[:3000])

        elif tool_name in ("dns_resolve", "reverse_dns"):
            lines.append(json.dumps(result, indent=2, default=str)[:1000])

        elif tool_name == "translate":
            lines.append(f"Source language: {result.get('detected_language', 'auto')}")
            lines.append(f"Target language: {result.get('target_language', '')}")
            lines.append(f"Translation service: {result.get('source', '')}")
            lines.append(f"\nOriginal: {result.get('original_text', '')}")
            lines.append(f"\nTranslated: {result.get('translated_text', '')}")

        elif tool_name == "detect_language":
            lines.append(f"Detected: {result.get('language_name', '')} ({result.get('detected_language', '')})")
            lines.append(f"Confidence: {result.get('confidence', 0):.0%}")

        elif tool_name == "suggest_leads":
            lines.append("Leads presented to researcher. Awaiting guidance on which to pursue.")

        else:
            lines.append(json.dumps(result, indent=2, default=str)[:3000])

        return "\n".join(lines)

    # ── Execution wrappers (inject API keys from config) ──────

    def _exec_web_search(self, query: str, max_results: int = 10, **kw) -> dict:
        return web_search(query, int(max_results))

    def _exec_news_search(self, query: str, days_back: int = 30,
                          language: str = "en", max_results: int = 10, **kw) -> dict:
        return news_search(query, config.NEWSAPI_KEY, int(days_back), int(max_results), language)

    def _exec_fetch_page(self, url: str, **kw) -> dict:
        return fetch_page(url)

    def _exec_reddit_search(self, query: str, subreddit: str = "",
                            sort: str = "relevance", time_filter: str = "month",
                            max_results: int = 15, **kw) -> dict:
        return reddit_search(
            query, config.REDDIT_CLIENT_ID, config.REDDIT_CLIENT_SECRET,
            config.REDDIT_USER_AGENT, subreddit, sort, time_filter, int(max_results)
        )

    def _exec_reddit_user(self, username: str, **kw) -> dict:
        return reddit_user_profile(username)

    def _exec_username_search(self, username: str, **kw) -> dict:
        return public_username_search(username)

    def _exec_whois(self, domain: str, **kw) -> dict:
        return whois_lookup(domain)

    def _exec_crtsh(self, domain: str, **kw) -> dict:
        return crtsh_search(domain)

    def _exec_shodan_host(self, ip: str, **kw) -> dict:
        return shodan_host(ip, config.SHODAN_API_KEY)

    def _exec_shodan_search(self, query: str, max_results: int = 10, **kw) -> dict:
        return shodan_search(query, config.SHODAN_API_KEY, int(max_results))

    def _exec_dns(self, domain: str, **kw) -> dict:
        return dns_resolve(domain)

    def _exec_rdns(self, ip: str, **kw) -> dict:
        return reverse_dns(ip)

    def _exec_translate(self, text: str, target_lang: str = "EN",
                        source_lang: str = "", **kw) -> dict:
        return translate_text(text, target_lang, source_lang, config.DEEPL_API_KEY)

    def _exec_detect_lang(self, text: str, **kw) -> dict:
        return detect_language(text)

    def _exec_suggest_leads(self, findings_summary: str = "", leads: str = "", **kw) -> dict:
        # Parse leads if it's a JSON string
        parsed_leads = leads
        if isinstance(leads, str):
            try:
                parsed_leads = json.loads(leads)
            except (json.JSONDecodeError, TypeError):
                parsed_leads = [{"description": leads}]

        return {
            "success": True,
            "source": "suggest_leads",
            "findings_summary": findings_summary,
            "leads": parsed_leads,
        }
