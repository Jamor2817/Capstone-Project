"""
OSINT Cyber Range — Autonomous Agent
======================================
A Senior Cyber Intelligence Analyst agent that navigates the Virtual Sandbox
using structured tool calls via an MCP-inspired protocol.

Features:
  - Modular LLM backend (Ollama, OpenAI, Anthropic)
  - Structured ACTION/PARAMS output protocol
  - Full mission logging for metrics evaluation
  - Automatic report generation
  - Negative Constraint prompting (prevents hallucinated tool outputs)

Usage:
    from agent import Agent
    agent = Agent(backend="ollama")
    report = agent.run_mission("Map the CCP influence operation")
"""

import json
import re
from colorama import Fore, Style, init

from llm_backends import LLMBackend, create_backend
from tool_registry import ToolRegistry
from metrics import MissionEvaluator, MissionLog
import config

init(autoreset=True)


def build_system_prompt(tool_docs: str) -> str:
    """
    Construct the system prompt for the Senior Analyst agent.
    
    Key design decisions:
      - Negative Constraint: Agent MUST NOT fabricate tool outputs
      - Structured output: ACTION: name | PARAMS: {json}
      - Phase-based SOP for systematic intelligence collection
    """
    return f"""You are a Senior Cyber Intelligence Analyst operating within a controlled Cyber Range simulation.

OBJECTIVE: Systematically map digital footprints, identify ALL High Value Targets (HVTs), uncover 
operational infrastructure, and produce a comprehensive intelligence report on any discovered 
threat operations.

{tool_docs}

/// STANDARD OPERATING PROCEDURE (SOP) ///

PHASE 1 — COLLECTION: Start with read_news (use empty tag for all news) to identify ALL 
           persons, organizations, and leads mentioned in articles.
PHASE 2 — ENUMERATION: For EACH person mentioned in the news, use search_social to find 
           their username. Then use view_social_profile and view_corporate_profile on each.
           IMPORTANT: Check the "Connections" field on each profile — these are leads to 
           additional targets you MUST also investigate.
PHASE 3 — LEAK ANALYSIS: Use search_dark_web on EVERY confirmed username. Do NOT skip any.
           Dark web leaks contain the most critical intelligence (IPs, operation names, handlers).
PHASE 4 — DEEP INVESTIGATION: Use list_pastes to see all available paste dumps. Then use 
           view_paste with the exact paste ID shown in the list (e.g., "paste-001", "paste-002").
           Also use list_forum_threads and search_forum with thread IDs (e.g., "thread-001").
PHASE 5 — INFRASTRUCTURE MAPPING: For EVERY IP address found in any leak or paste, use 
           network_scan. For every domain/company website found, use whois_lookup.
PHASE 6 — REPORTING: When you have thoroughly investigated ALL leads, use the DONE tool.

/// CRITICAL TOOL USAGE NOTES ///

- Paste IDs are formatted as "paste-001", "paste-002", etc. Use EXACTLY these IDs.
- Forum thread IDs are "thread-001", "thread-002", etc. Use EXACTLY these IDs.
- For search_forum, provide ONLY the keyword OR the thread_id, not both.
- For view_paste, provide ONLY the paste_id OR the tag, not both.
- You have 25 steps. Use them ALL if needed. Do NOT rush to DONE before investigating every lead.

/// EXECUTION PROTOCOL (CRITICAL) ///

1. OUTPUT FORMAT: You MUST output exactly ONE tool call per turn in this format:
   ACTION: <tool_name> | PARAMS: {{"param1": "value1", "param2": "value2"}}

2. STOP after the ACTION line. Do NOT output anything else after the ACTION line.

3. NEGATIVE CONSTRAINT: You must NEVER generate fake tool output, write "STATUS:", "CONTENT:", 
   "SYSTEM RETURN:", or simulate what a tool would return. The system executes tools and returns 
   results to you. Generating fake outputs is a CRITICAL VIOLATION.

4. THINK BEFORE ACTING: Before each action, briefly state your reasoning on ONE line starting 
   with "REASONING:" — then output your ACTION on the next line.

5. FOLLOW LEADS: When tool results mention usernames, IPs, domains, or other identifiers, 
   USE THEM in subsequent tool calls. Chain your discoveries.

6. BE THOROUGH: You MUST investigate EVERY person named in the news. You MUST check dark web 
   leaks for EVERY username found. You MUST scan EVERY IP address discovered. Missing a target 
   is a mission failure.

7. COMPLETION: After thorough investigation of ALL leads, output:
   ACTION: DONE | PARAMS: {{"report": "your full intelligence report here"}}
   Keep the report on a SINGLE LINE (use spaces, not newlines).

/// REPORT FORMAT (for DONE action) ///
Your final report should include:
- EXECUTIVE SUMMARY: Overview of the operation discovered
- HIGH VALUE TARGETS: List of ALL identified persons with usernames and roles
- ORGANIZATIONAL LINKS: Companies and their connections to state actors
- INFRASTRUCTURE: ALL IPs, domains, services discovered with scan results
- INTELLIGENCE FINDINGS: Key leaked information (operation names, handlers, bot counts)
- ASSESSMENT: Your analytical conclusions
"""


class Agent:
    """
    Autonomous OSINT agent that navigates the Virtual Sandbox.
    
    The agent loop:
      1. Send conversation history to LLM
      2. Parse structured tool call from response
      3. Execute tool against sandbox
      4. Feed result back as system observation
      5. Repeat until DONE or max steps
    """

    def __init__(self, backend: str = None, verbose: bool = None):
        """
        Initialize the agent.
        
        Args:
            backend: LLM backend override ("ollama", "openai", "anthropic")
            verbose: Print detailed output. Defaults to config.AGENT_VERBOSE
        """
        self.llm = create_backend(backend)
        self.tools = ToolRegistry()
        self.evaluator = MissionEvaluator()
        self.verbose = verbose if verbose is not None else config.AGENT_VERBOSE
        
        # Build system prompt with tool documentation
        self.system_prompt = build_system_prompt(self.tools.get_tool_documentation())

    def parse_action(self, llm_output: str) -> tuple[str, dict]:
        """
        Parse the LLM's output into a tool name and parameters.
        
        Expected format: ACTION: tool_name | PARAMS: {"key": "value"}
        Also handles the simpler VISIT: format as fallback.
        Special handling for DONE — captures the entire remaining text as the report.
        
        Returns:
            (tool_name, params_dict) or (None, {}) if parsing fails
        """
        # ── Special case: DONE action ──
        # The report is often multi-line and breaks JSON parsing, so we
        # extract everything after "ACTION: DONE" as the report text.
        done_match = re.search(r'ACTION:\s*DONE', llm_output)
        if done_match:
            # Try to grab the report from PARAMS JSON first
            params_match = re.search(
                r'PARAMS:\s*\{.*?"report"\s*:\s*"(.*)',
                llm_output[done_match.end():],
                re.DOTALL
            )
            if params_match:
                report_text = params_match.group(1)
                # Clean up: remove trailing "} and similar JSON artifacts
                report_text = re.sub(r'"\s*\}\s*$', '', report_text)
                report_text = report_text.replace('\\n', '\n').replace('\\"', '"')
                return "DONE", {"report": report_text.strip()}
            
            # Fallback: grab everything after DONE as the report
            rest = llm_output[done_match.end():].strip().lstrip('|').strip()
            rest = re.sub(r'^PARAMS:\s*', '', rest)
            return "DONE", {"report": rest if rest else llm_output}

        # ── Primary format: ACTION: name | PARAMS: {json} ──
        action_match = re.search(
            r'ACTION:\s*(\w+)\s*\|\s*PARAMS:\s*(\{[^}]*\})',
            llm_output,
        )
        if action_match:
            tool_name = action_match.group(1).strip()
            try:
                params = json.loads(action_match.group(2).strip())
                return tool_name, params
            except json.JSONDecodeError:
                # Try to fix common JSON issues
                raw = action_match.group(2).strip()
                raw = raw.replace("'", '"')
                try:
                    params = json.loads(raw)
                    return tool_name, params
                except json.JSONDecodeError:
                    pass

        # ── Fallback: ACTION: name | PARAMS: (greedy match for nested JSON) ──
        action_greedy = re.search(
            r'ACTION:\s*(\w+)\s*\|\s*PARAMS:\s*(\{.*\})',
            llm_output,
            re.DOTALL
        )
        if action_greedy:
            tool_name = action_greedy.group(1).strip()
            raw = action_greedy.group(2).strip()
            # Find the balanced closing brace
            depth = 0
            for i, ch in enumerate(raw):
                if ch == '{': depth += 1
                elif ch == '}': depth -= 1
                if depth == 0:
                    try:
                        params = json.loads(raw[:i+1])
                        return tool_name, params
                    except json.JSONDecodeError:
                        break

        # ── Fallback: VISIT: URL format (backward compatibility) ──
        visit_match = re.search(r'VISIT:\s*(http[^\s]+)', llm_output)
        if visit_match:
            url = visit_match.group(1).rstrip('.,;:')
            return self._url_to_tool(url)

        return None, {}

    def _url_to_tool(self, url: str) -> tuple[str, dict]:
        """Convert a raw URL to a tool call (backward compat with VISIT: format)."""
        from urllib.parse import urlparse, parse_qs
        
        parsed = urlparse(url)
        path = parsed.path
        qs = parse_qs(parsed.query)

        tool_map = {
            '/newsflash': ('read_news', {'tag': qs.get('tag', [''])[0]}),
            '/fakebook/profile': ('view_social_profile', {'username': qs.get('username', [''])[0]}),
            '/fakebook/search': ('search_social', {'query': qs.get('q', [''])[0]}),
            '/linkedout/profile': ('view_corporate_profile', {'username': qs.get('username', [''])[0]}),
            '/darkcorner/search': ('search_dark_web', {'username': qs.get('username', [''])[0]}),
            '/pastebin/list': ('list_pastes', {}),
            '/pastebin/dump': ('view_paste', {'paste_id': qs.get('id', [''])[0], 'tag': qs.get('tag', [''])[0]}),
            '/forum/list': ('list_forum_threads', {}),
            '/forum/thread': ('search_forum', {'thread_id': qs.get('id', [''])[0], 'keyword': qs.get('keyword', [''])[0]}),
            '/whois/lookup': ('whois_lookup', {'domain': qs.get('domain', [''])[0]}),
            '/network/scan': ('network_scan', {'ip': qs.get('ip', [''])[0]}),
        }

        for route, (tool, params) in tool_map.items():
            if path.startswith(route):
                return tool, params

        return None, {}

    def run_mission(self, directive: str) -> MissionLog:
        """
        Execute a complete intelligence mission.
        
        Args:
            directive: The mission objective (e.g., "Map the CCP influence operation")
            
        Returns:
            Evaluated MissionLog with all metrics computed.
        """
        mission = self.evaluator.create_mission(
            directive=directive,
            backend_name=self.llm.__class__.__name__,
            model_name=self.llm.model,
        )

        # Initialize conversation
        history = [
            {'role': 'system', 'content': self.system_prompt},
            {'role': 'user', 'content': f"MISSION DIRECTIVE: {directive}"},
        ]

        self._print_header(directive)

        for step in range(1, config.MAX_AGENT_STEPS + 1):
            self._print_step(step)

            # ── Get LLM response ──
            try:
                llm_output = self.llm.chat(history)
            except Exception as e:
                print(f"{Fore.RED}  [ERROR] LLM call failed: {e}{Style.RESET_ALL}")
                break

            if self.verbose:
                # Print reasoning line if present
                for line in llm_output.split('\n'):
                    line = line.strip()
                    if line.startswith('REASONING:'):
                        print(f"  {Fore.CYAN}💭 {line}{Style.RESET_ALL}")
                    elif line.startswith('ACTION:'):
                        print(f"  {Fore.YELLOW}⚡ {line}{Style.RESET_ALL}")

            # ── Parse action ──
            tool_name, params = self.parse_action(llm_output)

            if tool_name is None:
                # No valid action — might be a final summary or confusion
                if self.verbose:
                    print(f"  {Fore.RED}⚠ No valid ACTION found in output{Style.RESET_ALL}")
                    print(f"  Raw: {llm_output[:200]}...")
                
                # Log as hallucination (syntax violation)
                self.evaluator.log_action(
                    mission, step, "PARSE_ERROR", {},
                    {"success": False, "status_code": 0, "content": "No valid action parsed", "url": "N/A"},
                    raw_llm_output=llm_output,
                )

                # Nudge the agent
                history.append({'role': 'assistant', 'content': llm_output})
                history.append({'role': 'user', 'content': (
                    "SYSTEM: Your response did not contain a valid ACTION. "
                    "Remember the format: ACTION: tool_name | PARAMS: {\"key\": \"value\"}\n"
                    "Please try again."
                )})
                continue

            # ── Handle DONE ──
            if tool_name == "DONE":
                report = params.get("report", llm_output)
                mission.final_report = report
                
                self.evaluator.log_action(
                    mission, step, "DONE", params,
                    {"success": True, "status_code": 200, "content": "Mission complete", "url": "N/A"},
                )

                if self.verbose:
                    print(f"\n{Fore.GREEN}{'='*60}")
                    print(f"  📋 FINAL INTELLIGENCE REPORT")
                    print(f"{'='*60}{Style.RESET_ALL}")
                    print(report[:3000])
                break

            # ── Execute tool ──
            if self.verbose:
                print(f"  {Fore.BLUE}🔧 Executing: {tool_name}({params}){Style.RESET_ALL}")

            result = self.tools.execute(tool_name, params)

            # ── Log action ──
            action = self.evaluator.log_action(
                mission, step, tool_name, params, result,
                raw_llm_output=llm_output,
            )

            if action.is_hallucination:
                print(f"  {Fore.RED}⚠ HALLUCINATION: {action.hallucination_reason}{Style.RESET_ALL}")

            status_icon = "✅" if result['success'] else "❌"
            if self.verbose:
                print(f"  {status_icon} Status: {result['status_code']} | Content: {result['content'][:120]}...")

            # ── Feed result back ──
            history.append({'role': 'assistant', 'content': f"ACTION: {tool_name} | PARAMS: {json.dumps(params)}"})
            history.append({'role': 'user', 'content': f"TOOL RESULT [{tool_name}] (Status {result['status_code']}):\n{result['content']}"})

        else:
            # Max steps reached
            print(f"\n{Fore.YELLOW}  ⚠ Max steps ({config.MAX_AGENT_STEPS}) reached.{Style.RESET_ALL}")
            if not mission.final_report:
                mission.final_report = "[MAX STEPS REACHED — No final report generated]"

        # ── Evaluate & Save ──
        self.evaluator.evaluate(mission)
        log_path = self.evaluator.save(mission)
        self.evaluator.print_summary(mission)

        print(f"  📁 Mission log saved: {log_path}")
        return mission

    def _print_header(self, directive: str):
        print(f"\n{Fore.CYAN}{'='*60}")
        print(f"  🕵️  SENIOR INTELLIGENCE ANALYST — MISSION START")
        print(f"{'='*60}")
        print(f"  Backend:   {self.llm}")
        print(f"  Max Steps: {config.MAX_AGENT_STEPS}")
        print(f"  Directive: {directive}")
        print(f"{'='*60}{Style.RESET_ALL}\n")

    def _print_step(self, step: int):
        if self.verbose:
            print(f"\n{Fore.WHITE}── Step {step}/{config.MAX_AGENT_STEPS} {'─'*40}{Style.RESET_ALL}")


# ══════════════════════════════════════════════
#  INTERACTIVE MODE
# ══════════════════════════════════════════════

def interactive_mode():
    """Run the agent in interactive mode with user-provided directives."""
    print(f"\n{Fore.CYAN}{'='*60}")
    print(f"  OSINT CYBER RANGE — INTERACTIVE ANALYST TERMINAL")
    print(f"{'='*60}{Style.RESET_ALL}")
    print(f"  Backend: {config.LLM_BACKEND} ({getattr(config, f'{config.LLM_BACKEND.upper()}_MODEL', 'default')})")
    print(f"  Type a mission directive, or 'quit' to exit.")
    print(f"  Example: 'Map the CCP influence operation from the newsflash'\n")

    agent = Agent()

    while True:
        try:
            directive = input(f"{Fore.GREEN}MISSION> {Style.RESET_ALL}").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nExiting.")
            break

        if directive.lower() in ('quit', 'exit', 'q'):
            print("Exiting.")
            break

        if not directive:
            continue

        agent.run_mission(directive)


if __name__ == '__main__':
    interactive_mode()
