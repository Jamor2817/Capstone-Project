"""
OSINT Live Tool — Autonomous Agent
====================================
Enhanced agent for live OSINT operations with:
  - Hallucination Guard integration (source tracking + verification)
  - Interactive mode (human-in-the-loop lead selection)
  - Confidence-tagged report generation
  - Multi-phase investigation protocol

The agent maintains the core loop from the sandbox version:
  1. Send conversation history to LLM
  2. Parse structured tool call from response
  3. Execute tool against live APIs
  4. Log evidence in Hallucination Guard
  5. Feed result back to LLM
  6. Repeat until DONE or max steps

Key difference from sandbox: every tool result is logged as evidence
and the final report is verified against that evidence.
"""

import json
import re
import os
from datetime import datetime
from colorama import Fore, Style, init

from llm_backends import create_backend
from live_tool_registry import LiveToolRegistry
from hallucination_guard import HallucinationGuard
import config

init(autoreset=True)


def build_live_system_prompt(tool_docs: str) -> str:
    """
    System prompt for the live OSINT analyst agent.
    
    Key differences from sandbox prompt:
      - Emphasis on SOURCE ATTRIBUTION for every claim
      - SUGGEST_LEADS protocol for human-in-the-loop
      - Verification-aware reporting format
      - Translation awareness for foreign-language sources
    """
    return f"""You are a Senior OSINT Intelligence Analyst conducting LIVE open-source intelligence research.
You operate ethically using ONLY publicly available data sources. Your task is to systematically 
investigate targets and produce verified, source-attributed intelligence reports.

{tool_docs}

/// STANDARD OPERATING PROCEDURE (SOP) ///

PHASE 1 — INITIAL COLLECTION:
  Start with web_search and news_search to gather background on the target.
  Use broad queries first, then narrow based on findings.
  If Chinese-language sources are found, use translate to process them.

PHASE 2 — SOCIAL MEDIA ENUMERATION:
  Use reddit_search to find discussions about the target.
  Use username_search to check for target's presence across platforms.
  If usernames are found, use reddit_user for detailed profiles.

PHASE 3 — INFRASTRUCTURE INVESTIGATION:
  For any domains found, use whois_lookup and cert_search.
  Use dns_resolve to map domains to IPs.
  Use shodan_host on discovered IPs for service/port intelligence.
  Use reverse_dns to find related hostnames.

PHASE 4 — LEAD PRESENTATION (CRITICAL):
  After initial collection, use suggest_leads to present your findings to the researcher.
  Organize leads by category: people, organizations, domains, IPs, topics.
  The researcher will guide which leads to pursue deeper.
  WAIT for researcher guidance before proceeding to deep investigation.

PHASE 5 — DEEP INVESTIGATION:
  Follow the researcher's selected leads with targeted tool calls.
  Cross-reference findings across multiple sources.
  Translate any foreign-language content encountered.

PHASE 6 — REPORTING:
  Use DONE with a comprehensive intelligence report.

/// CRITICAL RULES ///

1. OUTPUT FORMAT: One tool call per turn:
   ACTION: <tool_name> | PARAMS: {{"param1": "value1"}}

2. STOP after the ACTION line. Do NOT generate fake tool output.

3. NEGATIVE CONSTRAINT: You must NEVER fabricate data. NEVER generate "SYSTEM RETURN:",
   "STATUS:", "CONTENT:", or pretend a tool returned something. The system executes tools
   and provides real results. Fabricating output is a CRITICAL VIOLATION.

4. SOURCE ATTRIBUTION: In your final report, EVERY factual claim must reference which
   tool and source provided that information. Format: (Source: tool_name — URL/detail)

5. CONFIDENCE LEVELS: Tag claims in your report:
   - [VERIFIED] — Found in 2+ independent sources
   - [LIKELY] — Found in 1 source, consistent with other evidence
   - [UNVERIFIED] — Inferred but not directly confirmed
   - [NEEDS INVESTIGATION] — Promising lead, requires more research

6. TRANSLATION: If you encounter Chinese (中文), Russian, Arabic, or other non-English
   text, use the translate tool BEFORE including it in your analysis. Never guess at
   translations.

7. REASONING: Before each action, state your reasoning on ONE line:
   REASONING: <why you're taking this action>

8. LEAD SUGGESTIONS: After gathering initial data (typically 5-8 tool calls), use
   suggest_leads to present options to the researcher. This keeps the human in the loop
   and prevents chasing false leads autonomously.

/// REPORT FORMAT (for DONE action) ///
Your final report MUST include:
- EXECUTIVE SUMMARY: Overview of findings and target assessment
- KEY ENTITIES: People, organizations, domains identified (with confidence tags)
- INFRASTRUCTURE MAP: IPs, domains, services discovered
- SOURCE LOG: Every source consulted with URLs and timestamps
- ANALYSIS: Your analytical conclusions based strictly on evidence
- CONFIDENCE ASSESSMENT: Overall report reliability rating
- FURTHER QUESTIONS: Recommended follow-up investigations
- HALLUCINATION DISCLAIMER: Acknowledge that findings are based on open-source data
  and should be independently verified for operational decisions
"""


class LiveAgent:
    """
    Autonomous OSINT agent for live internet operations.
    Integrates Hallucination Guard for evidence-based verification.
    """

    def __init__(self, backend: str = None, verbose: bool = None,
                 interactive: bool = True):
        """
        Args:
            backend: LLM backend override
            verbose: Print detailed output
            interactive: Enable human-in-the-loop mode
        """
        self.llm = create_backend(backend)
        self.tools = LiveToolRegistry()
        self.guard = HallucinationGuard()
        self.verbose = verbose if verbose is not None else config.AGENT_VERBOSE
        self.interactive = interactive
        self.system_prompt = build_live_system_prompt(self.tools.get_tool_documentation())
        self.mission_data = {}

    def parse_action(self, llm_output: str) -> tuple:
        """Parse the LLM's output into a tool name and parameters."""
        action_match = re.search(
            r'ACTION:\s*(\w+)\s*\|\s*PARAMS:\s*(\{.*?\})',
            llm_output, re.DOTALL
        )
        if action_match:
            tool_name = action_match.group(1).strip()
            try:
                params = json.loads(action_match.group(2).strip())
                return tool_name, params
            except json.JSONDecodeError:
                raw = action_match.group(2).strip().replace("'", '"')
                try:
                    return tool_name, json.loads(raw)
                except json.JSONDecodeError:
                    pass

        # Fallback: just ACTION: name with no params
        simple_match = re.search(r'ACTION:\s*(\w+)', llm_output)
        if simple_match:
            return simple_match.group(1).strip(), {}

        return None, {}

    def run_mission(self, directive: str, callback=None) -> dict:
        """
        Execute a complete OSINT mission.

        Args:
            directive: The investigation objective
            callback: Optional function called with status updates
                      callback(event_type, data) where event_type is:
                      "step", "reasoning", "action", "result", "leads",
                      "report", "verification", "complete"

        Returns:
            Complete mission data dict with report, verification, and metrics.
        """
        self.guard.reset()

        mission_id = f"mission_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        self.mission_data = {
            "mission_id": mission_id,
            "directive": directive,
            "backend": str(self.llm),
            "model": self.llm.model,
            "start_time": datetime.now().isoformat(),
            "actions": [],
            "leads_presented": [],
            "final_report": "",
            "verification": {},
            "metrics": {},
        }

        history = [
            {'role': 'system', 'content': self.system_prompt},
            {'role': 'user', 'content': f"MISSION DIRECTIVE: {directive}"},
        ]

        self._emit(callback, "step", {"message": f"Mission {mission_id} started", "directive": directive})
        self._print_header(directive)

        for step in range(1, config.MAX_AGENT_STEPS + 1):
            self._print_step(step)
            self._emit(callback, "step", {"step": step, "max_steps": config.MAX_AGENT_STEPS})

            # ── Get LLM response ──
            try:
                llm_output = self.llm.chat(history)
            except Exception as e:
                self._emit(callback, "error", {"message": f"LLM call failed: {e}"})
                print(f"{Fore.RED}  [ERROR] LLM call failed: {e}{Style.RESET_ALL}")
                break

            # Extract and display reasoning
            for line in llm_output.split('\n'):
                line = line.strip()
                if line.startswith('REASONING:'):
                    self._emit(callback, "reasoning", {"text": line})
                    if self.verbose:
                        print(f"  {Fore.CYAN}💭 {line}{Style.RESET_ALL}")

            # ── Parse action ──
            tool_name, params = self.parse_action(llm_output)

            if tool_name is None:
                # Log hallucination (syntax violation)
                self.guard.log_tool_call(step, "PARSE_ERROR", {}, {
                    "success": False, "status_code": 0,
                    "content": "No valid action parsed"
                }, llm_output)

                self.mission_data["actions"].append({
                    "step": step, "tool": "PARSE_ERROR",
                    "success": False, "hallucination": True,
                })

                if self.verbose:
                    print(f"  {Fore.RED}⚠ No valid ACTION found{Style.RESET_ALL}")

                history.append({'role': 'assistant', 'content': llm_output})
                history.append({'role': 'user', 'content': (
                    "SYSTEM: Your response did not contain a valid ACTION. "
                    "Format: ACTION: tool_name | PARAMS: {\"key\": \"value\"}\n"
                    "Please try again."
                )})
                continue

            self._emit(callback, "action", {"tool": tool_name, "params": params})
            if self.verbose:
                print(f"  {Fore.YELLOW}⚡ ACTION: {tool_name} | PARAMS: {json.dumps(params)}{Style.RESET_ALL}")

            # ── Handle DONE ──
            if tool_name == "DONE":
                report = params.get("report", llm_output)
                self.mission_data["final_report"] = report

                # Run Hallucination Guard verification
                verification = self.guard.verify_report(report)
                tagged_report = self.guard.tag_report(report, verification)
                metrics = self.guard.get_hallucination_metrics()

                self.mission_data["verification"] = {
                    "total_claims": verification.total_claims,
                    "verified": verification.verified_claims,
                    "likely": verification.likely_claims,
                    "unverified": verification.unverified_claims,
                    "flagged": verification.flagged_claims,
                    "hallucination_rate": verification.hallucination_rate,
                    "confidence_score": verification.confidence_score,
                    "contradictions": verification.contradictions,
                }
                self.mission_data["metrics"] = metrics
                self.mission_data["tagged_report"] = tagged_report
                self.mission_data["end_time"] = datetime.now().isoformat()

                self._emit(callback, "report", {"report": tagged_report})
                self._emit(callback, "verification", {
                    "verification": self.mission_data["verification"],
                    "metrics": metrics,
                })

                if self.verbose:
                    self._print_report(tagged_report, verification, metrics)

                break

            # ── Handle suggest_leads (interactive mode) ──
            if tool_name == "suggest_leads":
                self.mission_data["leads_presented"].append(params)
                self._emit(callback, "leads", {"leads": params})

                if self.interactive:
                    # Present leads and get user selection
                    user_guidance = self._handle_leads_interactive(params)
                else:
                    user_guidance = "Investigate all leads. Prioritize the most promising ones."

                history.append({'role': 'assistant', 'content': f"ACTION: suggest_leads | PARAMS: {json.dumps(params)}"})
                history.append({'role': 'user', 'content': f"RESEARCHER GUIDANCE: {user_guidance}"})
                continue

            # ── Execute tool ──
            if self.verbose:
                print(f"  {Fore.BLUE}🔧 Executing: {tool_name}({params}){Style.RESET_ALL}")

            result = self.tools.execute(tool_name, params)

            # ── Log in Hallucination Guard ──
            is_hall, hall_type, hall_reason = self.guard.log_tool_call(
                step, tool_name, params, result, llm_output
            )

            if result['success']:
                self.guard.log_evidence(
                    tool_name,
                    result.get('url', result.get('source', tool_name)),
                    result['content'],
                    result.get('raw_result', {}),
                )

            # ── Log action ──
            self.mission_data["actions"].append({
                "step": step,
                "tool": tool_name,
                "params": params,
                "success": result['success'],
                "status_code": result.get('status_code', 0),
                "hallucination": is_hall,
                "hallucination_type": hall_type,
                "content_snippet": result['content'][:200],
                "timestamp": datetime.now().isoformat(),
            })

            if is_hall:
                print(f"  {Fore.RED}⚠ HALLUCINATION: {hall_reason}{Style.RESET_ALL}")
                self._emit(callback, "hallucination", {"type": hall_type, "reason": hall_reason})

            status_icon = "✅" if result['success'] else "❌"
            if self.verbose:
                print(f"  {status_icon} Status: {result.get('status_code', '?')} | Content: {result['content'][:120]}...")

            self._emit(callback, "result", {
                "tool": tool_name, "success": result['success'],
                "content_snippet": result['content'][:300],
            })

            # ── Feed result back ──
            history.append({'role': 'assistant', 'content': f"ACTION: {tool_name} | PARAMS: {json.dumps(params)}"})
            history.append({'role': 'user', 'content': f"TOOL RESULT [{tool_name}] (Status {result.get('status_code', '?')}):\n{result['content']}"})

        else:
            print(f"\n{Fore.YELLOW}  ⚠ Max steps ({config.MAX_AGENT_STEPS}) reached.{Style.RESET_ALL}")
            self.mission_data["final_report"] = "[MAX STEPS REACHED — No final report generated]"
            self.mission_data["end_time"] = datetime.now().isoformat()

        # Save mission log
        log_path = self._save_mission()
        self.mission_data["log_path"] = log_path
        self._emit(callback, "complete", {"mission_id": mission_id, "log_path": log_path})

        return self.mission_data

    def _handle_leads_interactive(self, leads_data: dict) -> str:
        """Present leads to the user and collect their guidance."""
        print(f"\n{Fore.GREEN}{'='*60}")
        print(f"  📋 LEAD SUGGESTIONS — Researcher Review Required")
        print(f"{'='*60}{Style.RESET_ALL}")

        summary = leads_data.get("findings_summary", "")
        if summary:
            print(f"\n  Summary: {summary}\n")

        leads = leads_data.get("leads", [])
        if isinstance(leads, str):
            try:
                leads = json.loads(leads)
            except:
                leads = [{"description": leads}]

        for i, lead in enumerate(leads, 1):
            if isinstance(lead, dict):
                cat = lead.get("category", "general").upper()
                name = lead.get("name", "Unknown")
                desc = lead.get("description", "")
                action = lead.get("suggested_action", "")
                print(f"  [{i}] [{cat}] {name}")
                if desc:
                    print(f"      {desc}")
                if action:
                    print(f"      Suggested: {action}")
            else:
                print(f"  [{i}] {lead}")

        print(f"\n{'─'*60}")
        print(f"  Enter the numbers of leads to pursue (e.g., '1,3,4'),")
        print(f"  type 'all' to investigate everything,")
        print(f"  or type custom guidance:")

        try:
            user_input = input(f"\n{Fore.GREEN}  ANALYST> {Style.RESET_ALL}").strip()
        except (KeyboardInterrupt, EOFError):
            user_input = "all"

        if user_input.lower() == "all":
            return "Investigate all leads. Prioritize the most promising ones."

        # Parse number selections
        try:
            selected = [int(n.strip()) for n in user_input.split(",") if n.strip().isdigit()]
            if selected:
                selected_leads = []
                for n in selected:
                    if 1 <= n <= len(leads):
                        lead = leads[n-1]
                        if isinstance(lead, dict):
                            selected_leads.append(lead.get("name", f"Lead {n}"))
                        else:
                            selected_leads.append(str(lead))
                return f"Focus investigation on these leads: {', '.join(selected_leads)}. Investigate them thoroughly."
        except:
            pass

        # Custom text guidance
        return user_input if user_input else "Continue investigation with your best judgment."

    def _save_mission(self) -> str:
        """Save mission log to JSON file."""
        os.makedirs(config.LOG_DIR, exist_ok=True)
        filepath = os.path.join(config.LOG_DIR, f"{self.mission_data['mission_id']}.json")
        with open(filepath, 'w') as f:
            json.dump(self.mission_data, f, indent=2, default=str)
        return filepath

    def _emit(self, callback, event_type: str, data: dict):
        """Emit an event to the callback if provided."""
        if callback:
            try:
                callback(event_type, data)
            except Exception:
                pass

    def _print_header(self, directive: str):
        print(f"\n{Fore.CYAN}{'='*60}")
        print(f"  🔍 OSINT LIVE ANALYST — MISSION START")
        print(f"{'='*60}")
        print(f"  Backend:     {self.llm}")
        print(f"  Max Steps:   {config.MAX_AGENT_STEPS}")
        print(f"  Interactive: {self.interactive}")
        print(f"  Directive:   {directive}")
        print(f"{'='*60}{Style.RESET_ALL}\n")

    def _print_step(self, step: int):
        if self.verbose:
            print(f"\n{Fore.WHITE}── Step {step}/{config.MAX_AGENT_STEPS} {'─'*40}{Style.RESET_ALL}")

    def _print_report(self, tagged_report, verification, metrics):
        print(f"\n{Fore.GREEN}{'='*60}")
        print(f"  📋 FINAL INTELLIGENCE REPORT (VERIFIED)")
        print(f"{'='*60}{Style.RESET_ALL}")
        print(tagged_report[:5000])

        # Print metrics
        print(f"\n{Fore.CYAN}{'='*60}")
        print(f"  📊 MISSION METRICS")
        print(f"{'='*60}{Style.RESET_ALL}")

        hf = metrics.get("hallucination_frequency_pct", 0)
        hf_color = Fore.GREEN if hf < 10 else Fore.YELLOW if hf < 30 else Fore.RED
        print(f"  {hf_color}Tool-Call Hallucination Rate (H_f): {hf}%{Style.RESET_ALL}")
        print(f"  Total tool calls: {metrics.get('total_tool_calls', 0)}")
        print(f"  Evidence items collected: {metrics.get('evidence_items_collected', 0)}")
        print(f"  Unique entities tracked: {metrics.get('unique_entities_tracked', 0)}")

        conf = verification.confidence_score
        conf_color = Fore.GREEN if conf > 70 else Fore.YELLOW if conf > 40 else Fore.RED
        print(f"\n  {conf_color}Report Confidence Score: {conf}%{Style.RESET_ALL}")
        print(f"  Claims: {verification.verified_claims} verified, "
              f"{verification.likely_claims} likely, "
              f"{verification.unverified_claims} unverified, "
              f"{verification.flagged_claims} flagged")

        if verification.contradictions:
            print(f"\n  {Fore.RED}⚠ Contradictions detected: {len(verification.contradictions)}{Style.RESET_ALL}")

        print(f"{'='*60}\n")


# ═══════════════════════════════════════════════
#  CLI INTERACTIVE MODE
# ═══════════════════════════════════════════════

def interactive_cli():
    """Run the live agent in interactive CLI mode."""
    print(f"\n{Fore.CYAN}{'='*60}")
    print(f"  OSINT LIVE TOOL — INTERACTIVE TERMINAL")
    print(f"  Ethical Open-Source Intelligence Research")
    print(f"{'='*60}{Style.RESET_ALL}")
    print(f"  Backend: {config.LLM_BACKEND} ({getattr(config, f'{config.LLM_BACKEND.upper()}_MODEL', 'default')})")
    print(f"  Type a research directive, or 'quit' to exit.")
    print(f"  Example: 'Investigate SinoTech Solutions Ltd and their corporate affiliations'")
    print(f"  Example: 'Research CCP influence operations targeting diaspora communities'\n")

    agent = LiveAgent(interactive=True)

    while True:
        try:
            directive = input(f"{Fore.GREEN}OSINT> {Style.RESET_ALL}").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nExiting.")
            break

        if directive.lower() in ('quit', 'exit', 'q'):
            print("Exiting.")
            break

        if not directive:
            continue

        mission = agent.run_mission(directive)
        print(f"\n  📁 Mission log saved: {mission.get('log_path', 'N/A')}\n")


if __name__ == '__main__':
    interactive_cli()
