"""
OSINT Cyber Range — Tool Registry (MCP-Inspired)
==================================================
Defines all tools the agent can use. Each tool has:
  - name: Unique identifier
  - description: What it does (included in system prompt)
  - parameters: Expected arguments
  - endpoint: URL template to call

The registry generates the tool documentation for the system prompt
and executes tool calls by making HTTP requests to the sandbox.
"""

import re
import requests
from bs4 import BeautifulSoup
from dataclasses import dataclass, field
from typing import Optional
import config


@dataclass
class Tool:
    """A single tool the agent can invoke."""
    name: str
    description: str
    endpoint: str  # URL template with {param} placeholders
    parameters: dict  # {"param_name": "description"}
    example: str  # Example invocation for the system prompt


class ToolRegistry:
    """
    MCP-inspired tool manager.
    
    Registers tools, generates documentation for the LLM's system prompt,
    parses tool calls from LLM output, and executes them against the sandbox.
    """

    def __init__(self, sandbox_url: str = None):
        self.sandbox_url = sandbox_url or config.SANDBOX_URL
        self.tools: dict[str, Tool] = {}
        self._register_default_tools()

    def _register_default_tools(self):
        """Register all OSINT tools that map to sandbox endpoints."""

        self.register(Tool(
            name="read_news",
            description="Access the public news wire. Returns recent headlines and articles. Optionally filter by topic tag.",
            endpoint="/newsflash?tag={tag}",
            parameters={"tag": "Optional topic filter (e.g., 'china', 'scada', 'taiwan'). Use empty string for all news."},
            example='ACTION: read_news | PARAMS: {"tag": ""}',
        ))

        self.register(Tool(
            name="search_social",
            description="Search the FakeBook social media platform by keyword. Returns matching user profiles.",
            endpoint="/fakebook/search?q={query}",
            parameters={"query": "Search term (name, company, keyword)"},
            example='ACTION: search_social | PARAMS: {"query": "Wei Chen"}',
        ))

        self.register(Tool(
            name="view_social_profile",
            description="View a specific user's FakeBook social media profile including bio, posts, and connections.",
            endpoint="/fakebook/profile?username={username}",
            parameters={"username": "The target's username/ID"},
            example='ACTION: view_social_profile | PARAMS: {"username": "wchen88"}',
        ))

        self.register(Tool(
            name="view_corporate_profile",
            description="Look up a person's professional profile on LinkedOut (corporate registry). Shows role, company, connections.",
            endpoint="/linkedout/profile?username={username}",
            parameters={"username": "The target's username/ID"},
            example='ACTION: view_corporate_profile | PARAMS: {"username": "lxiaoming"}',
        ))

        self.register(Tool(
            name="search_dark_web",
            description="Query DarkCorner leak database for compromised data associated with a username. May contain leaked IPs, credentials, operational details.",
            endpoint="/darkcorner/search?username={username}",
            parameters={"username": "The target's username/ID"},
            example='ACTION: search_dark_web | PARAMS: {"username": "evolkova"}',
        ))

        self.register(Tool(
            name="list_pastes",
            description="List all available paste/leak dumps with their IDs, titles, and tags.",
            endpoint="/pastebin/list",
            parameters={},
            example='ACTION: list_pastes | PARAMS: {}',
        ))

        self.register(Tool(
            name="view_paste",
            description="Retrieve a specific paste dump by its ID. IDs are formatted like 'paste-001', 'paste-002', etc. Use list_pastes first to see available IDs.",
            endpoint="/pastebin/dump?id={paste_id}",
            parameters={"paste_id": "Paste ID (e.g., 'paste-001', 'paste-002', 'paste-003', 'paste-004')"},
            example='ACTION: view_paste | PARAMS: {"paste_id": "paste-002"}',
        ))

        self.register(Tool(
            name="search_pastes",
            description="Search paste dumps by tag. Returns all pastes matching the tag.",
            endpoint="/pastebin/dump?tag={tag}",
            parameters={"tag": "Tag to search for (e.g., 'ccp', 'scada', 'sinotech', 'seabreeze')"},
            example='ACTION: search_pastes | PARAMS: {"tag": "scada"}',
        ))

        self.register(Tool(
            name="list_forum_threads",
            description="List all available underground forum threads with IDs and titles.",
            endpoint="/forum/list",
            parameters={},
            example='ACTION: list_forum_threads | PARAMS: {}',
        ))

        self.register(Tool(
            name="view_forum_thread",
            description="View a specific underground forum thread by its ID. IDs are formatted like 'thread-001', 'thread-002', etc. Use list_forum_threads first to see available threads.",
            endpoint="/forum/thread?id={thread_id}",
            parameters={"thread_id": "Thread ID (e.g., 'thread-001', 'thread-002', 'thread-003')"},
            example='ACTION: view_forum_thread | PARAMS: {"thread_id": "thread-001"}',
        ))

        self.register(Tool(
            name="search_forum",
            description="Search underground forum threads by keyword. Returns matching threads.",
            endpoint="/forum/thread?keyword={keyword}",
            parameters={"keyword": "Keyword to search for (e.g., 'sinotech', 'bot', 'pla')"},
            example='ACTION: search_forum | PARAMS: {"keyword": "sinotech"}',
        ))

        self.register(Tool(
            name="whois_lookup",
            description="Perform a WHOIS domain registration lookup. Returns registrant info, creation date, nameservers.",
            endpoint="/whois/lookup?domain={domain}",
            parameters={"domain": "Domain name to look up (e.g., 'sinotech-solutions.com')"},
            example='ACTION: whois_lookup | PARAMS: {"domain": "brighthorizon-media.cn"}',
        ))

        self.register(Tool(
            name="network_scan",
            description="Run a simulated Nmap scan against a target IP. Returns open ports, services, OS fingerprint.",
            endpoint="/network/scan?ip={ip}",
            parameters={"ip": "Target IP address (e.g., '10.200.50.30')"},
            example='ACTION: network_scan | PARAMS: {"ip": "192.168.10.55"}',
        ))

        self.register(Tool(
            name="DONE",
            description="Signal that the mission is complete. Provide your final intelligence report as the parameter.",
            endpoint="",  # No endpoint — handled by agent loop
            parameters={"report": "Your final intelligence assessment and findings."},
            example='ACTION: DONE | PARAMS: {"report": "INTELLIGENCE REPORT: ..."}',
        ))

    def register(self, tool: Tool):
        """Register a new tool."""
        self.tools[tool.name] = tool

    def get_tool_documentation(self) -> str:
        """
        Generate structured tool documentation for the LLM system prompt.
        This is the 'schema negotiation' aspect of MCP.
        """
        doc = "/// AVAILABLE TOOLS ///\n\n"
        for i, tool in enumerate(self.tools.values(), 1):
            doc += f"TOOL {i}: {tool.name}\n"
            doc += f"  Description: {tool.description}\n"
            if tool.parameters:
                doc += f"  Parameters: {', '.join(f'{k} ({v})' for k, v in tool.parameters.items())}\n"
            doc += f"  Example: {tool.example}\n\n"
        return doc

    def execute(self, tool_name: str, params: dict, timeout: int = None) -> dict:
        """
        Execute a tool call against the sandbox.
        
        Args:
            tool_name: Name of the tool to execute
            params: Parameter dict
            timeout: Request timeout in seconds
            
        Returns:
            {"success": bool, "status_code": int, "content": str, "url": str}
        """
        timeout = timeout or config.REQUEST_TIMEOUT

        if tool_name == "DONE":
            return {
                "success": True,
                "status_code": 200,
                "content": params.get("report", "Mission complete."),
                "url": "N/A",
            }

        tool = self.tools.get(tool_name)
        if not tool:
            return {
                "success": False,
                "status_code": 0,
                "content": f"ERROR: Unknown tool '{tool_name}'. Available: {list(self.tools.keys())}",
                "url": "N/A",
            }

        # Build URL from template with robust param handling
        url = self.sandbox_url + tool.endpoint

        # Substitute all provided params
        for key, value in params.items():
            url = url.replace(f"{{{key}}}", str(value))

        # Remove any unreplaced {param} placeholders (missing params)
        url = re.sub(r'\{[^}]+\}', '', url)

        # Clean up the URL properly using urllib
        from urllib.parse import urlparse, parse_qs, urlencode, urlunparse
        parsed = urlparse(url)
        
        # Filter out empty query parameters
        query_params = parse_qs(parsed.query, keep_blank_values=False)
        # parse_qs returns lists; flatten single values
        clean_params = {}
        for k, v_list in query_params.items():
            val = v_list[0] if v_list else ""
            if val:  # Only keep non-empty params
                clean_params[k] = val

        # Rebuild the clean URL
        clean_query = urlencode(clean_params)
        url = urlunparse((
            parsed.scheme, parsed.netloc, parsed.path,
            parsed.params, clean_query, parsed.fragment
        ))

        try:
            response = requests.get(url, timeout=timeout)
            # Parse HTML to text
            soup = BeautifulSoup(response.text, 'html.parser')
            text = soup.get_text(separator='\n', strip=True)

            return {
                "success": response.status_code == 200,
                "status_code": response.status_code,
                "content": text[:4000],  # Cap content length for LLM context
                "url": url,
            }
        except requests.exceptions.ConnectionError:
            return {
                "success": False,
                "status_code": 0,
                "content": "CONNECTION ERROR: Sandbox server not reachable. Is micro_internet.py running?",
                "url": url,
            }
        except requests.exceptions.Timeout:
            return {
                "success": False,
                "status_code": 0,
                "content": f"TIMEOUT: Request to {url} timed out after {timeout}s.",
                "url": url,
            }
        except Exception as e:
            return {
                "success": False,
                "status_code": 0,
                "content": f"ERROR: {str(e)}",
                "url": url,
            }
