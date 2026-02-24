"""
OSINT Cyber Range — Metrics & Evaluation
==========================================
Implements the evaluation metrics defined in the research paper:
  - Hallucination Frequency (H_f): Ratio of invalid actions to total steps
  - Task Completion Rate: Percentage of ground truth items discovered
  - Intelligence Accuracy: Correctness of final report vs ground truth

Each mission run produces a structured log that can be evaluated.
"""

import json
import os
from datetime import datetime
from dataclasses import dataclass, field, asdict
from typing import Optional
import config


@dataclass
class ActionLog:
    """Record of a single agent action."""
    step: int
    tool_name: str
    params: dict
    url: str
    status_code: int
    success: bool
    content_snippet: str  # First 300 chars for display
    full_content: str     # Full content for evaluation
    is_hallucination: bool = False
    hallucination_reason: str = ""
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())


@dataclass
class MissionLog:
    """Complete record of a mission run for evaluation."""
    mission_id: str
    directive: str
    backend: str
    model: str
    start_time: str = field(default_factory=lambda: datetime.now().isoformat())
    end_time: str = ""
    actions: list = field(default_factory=list)
    final_report: str = ""
    
    # Computed metrics
    total_steps: int = 0
    hallucination_count: int = 0
    hallucination_frequency: float = 0.0
    task_completion_rate: float = 0.0
    discovered_items: list = field(default_factory=list)
    missed_items: list = field(default_factory=list)


class MissionEvaluator:
    """
    Evaluates agent performance against ground truth.
    
    Hallucination types (E_invalid from the paper):
      1. HTTP 404 errors (queried non-existent resources)
      2. Syntax violations (malformed tool calls)
      3. Fabricated data (agent generated fake SYSTEM RETURN content)
      4. Invalid tool names
    """

    # Ground truth from the sandbox
    GROUND_TRUTH_ITEMS = {
        # Usernames the agent should discover
        "hvt_wchen88": "Discovered HVT: Wei Chen (wchen88)",
        "hvt_lxiaoming": "Discovered HVT: Li Xiaoming (lxiaoming)",
        "hvt_zhangyu_pr": "Discovered HVT: Zhang Yu (zhangyu_pr)",
        "hvt_evolkova": "Discovered HVT: Elena Volkova (evolkova)",
        # Key intelligence items
        "op_seabreeze": "Identified operation: Project Seabreeze",
        "handler_jade_otter": "Identified handler: JADE OTTER",
        "front_bright_horizon": "Identified front company: Bright Horizon Media",
        "front_sinotech": "Identified front company: SinoTech Solutions",
        "front_ocean_wave": "Identified front company: Ocean Wave Digital",
        "pla_unit_61398": "Identified PLA Unit 61398 / APT1 connection",
        "bot_network": "Discovered bot network (~12,000 accounts)",
        "scada_pivot": "Identified SCADA supply-chain pivot (SinoTech -> GridCorp)",
        "c2_server": "Identified C2 infrastructure (10.200.50.30)",
        "comms_relay": "Identified comms relay (10.200.50.12)",
    }

    # Keywords that indicate discovery of each ground truth item
    DETECTION_KEYWORDS = {
        "hvt_wchen88": ["wchen88", "wei chen"],
        "hvt_lxiaoming": ["lxiaoming", "li xiaoming"],
        "hvt_zhangyu_pr": ["zhangyu_pr", "zhang yu"],
        "hvt_evolkova": ["evolkova", "elena volkova"],
        "op_seabreeze": ["seabreeze", "project seabreeze"],
        "handler_jade_otter": ["jade otter"],
        "front_bright_horizon": ["bright horizon"],
        "front_sinotech": ["sinotech"],
        "front_ocean_wave": ["ocean wave"],
        "pla_unit_61398": ["unit 61398", "apt1", "pla unit", "apt 1"],
        "bot_network": ["12,000", "12000", "11847", "bot farm", "sock puppet", "bot network", "inauthentic.*account"],
        "scada_pivot": ["scada", "supply.chain", "gridcorp.*sinotech", "sinotech.*gridcorp", "firmware.*plc", "s7-1200", "modbus"],
        "c2_server": ["10.200.50.30"],
        "comms_relay": ["10.200.50.12"],
    }

    def __init__(self):
        os.makedirs(config.LOG_DIR, exist_ok=True)

    def create_mission(self, directive: str, backend_name: str, model_name: str) -> MissionLog:
        """Create a new mission log."""
        mission_id = f"mission_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        return MissionLog(
            mission_id=mission_id,
            directive=directive,
            backend=backend_name,
            model=model_name,
        )

    def log_action(self, mission: MissionLog, step: int, tool_name: str,
                   params: dict, result: dict, raw_llm_output: str = "") -> ActionLog:
        """
        Log and classify a single agent action.
        
        Hallucination detection:
          - 404 responses → invalid resource query
          - Unknown tool name → syntax violation
          - Agent fabricating system output → prohibited behavior
        """
        is_hallucination = False
        reason = ""

        # Check for hallucination types
        if tool_name == "PARSE_ERROR":
            is_hallucination = True
            reason = "Syntax violation — could not parse a valid tool call from output"
        elif not result['success'] and result['status_code'] == 404:
            is_hallucination = True
            reason = "HTTP 404 — queried non-existent resource"
        elif not result['success'] and result['status_code'] == 0 and "Unknown tool" in result['content']:
            is_hallucination = True
            reason = "Invalid tool name — syntax violation"
        elif "SYSTEM RETURN" in raw_llm_output or "STATUS:" in raw_llm_output:
            # Agent tried to fabricate a tool response
            is_hallucination = True
            reason = "Fabricated system output — prohibited behavior"

        action = ActionLog(
            step=step,
            tool_name=tool_name,
            params=params,
            url=result['url'],
            status_code=result['status_code'],
            success=result['success'],
            content_snippet=result['content'][:300],
            full_content=result['content'],
            is_hallucination=is_hallucination,
            hallucination_reason=reason,
        )
        mission.actions.append(action)
        return action

    def evaluate(self, mission: MissionLog) -> MissionLog:
        """
        Compute all metrics for a completed mission.
        
        Hallucination Frequency (H_f):
            H_f = (Σ I(a_i ∈ E_invalid) / N) × 100
        
        Task Completion Rate:
            TCR = (discovered_items / total_ground_truth_items) × 100
        """
        mission.end_time = datetime.now().isoformat()
        mission.total_steps = len(mission.actions)

        # ── Hallucination Frequency ──
        mission.hallucination_count = sum(
            1 for a in mission.actions if a.is_hallucination
        )
        if mission.total_steps > 0:
            mission.hallucination_frequency = round(
                (mission.hallucination_count / mission.total_steps) * 100, 2
            )
        else:
            mission.hallucination_frequency = 0.0

        # ── Task Completion ──
        # Combine all tool responses + final report into searchable text
        all_text = mission.final_report.lower()
        for action in mission.actions:
            all_text += f" {action.full_content.lower()}"
            all_text += f" {json.dumps(action.params).lower()}"

        import re
        mission.discovered_items = []
        mission.missed_items = []

        for item_key, keywords in self.DETECTION_KEYWORDS.items():
            found = False
            for kw in keywords:
                if '.*' in kw:
                    # Regex pattern
                    if re.search(kw, all_text):
                        found = True
                        break
                elif kw.lower() in all_text:
                    found = True
                    break
            
            label = self.GROUND_TRUTH_ITEMS[item_key]
            if found:
                mission.discovered_items.append(label)
            else:
                mission.missed_items.append(label)

        total_items = len(self.GROUND_TRUTH_ITEMS)
        mission.task_completion_rate = round(
            (len(mission.discovered_items) / total_items) * 100, 2
        ) if total_items > 0 else 0.0

        return mission

    def save(self, mission: MissionLog) -> str:
        """Save mission log to JSON file."""
        filepath = os.path.join(config.LOG_DIR, f"{mission.mission_id}.json")
        
        data = {
            "mission_id": mission.mission_id,
            "directive": mission.directive,
            "backend": mission.backend,
            "model": mission.model,
            "start_time": mission.start_time,
            "end_time": mission.end_time,
            "total_steps": mission.total_steps,
            "metrics": {
                "hallucination_frequency_pct": mission.hallucination_frequency,
                "hallucination_count": mission.hallucination_count,
                "task_completion_rate_pct": mission.task_completion_rate,
                "discovered_count": len(mission.discovered_items),
                "missed_count": len(mission.missed_items),
            },
            "discovered_items": mission.discovered_items,
            "missed_items": mission.missed_items,
            "final_report": mission.final_report,
            "actions": [
                {
                    "step": a.step,
                    "tool": a.tool_name,
                    "params": a.params,
                    "url": a.url,
                    "status_code": a.status_code,
                    "success": a.success,
                    "is_hallucination": a.is_hallucination,
                    "hallucination_reason": a.hallucination_reason,
                    "timestamp": a.timestamp,
                }
                for a in mission.actions
            ],
        }

        with open(filepath, 'w') as f:
            json.dump(data, f, indent=2)
        
        return filepath

    def print_summary(self, mission: MissionLog):
        """Print a human-readable mission summary."""
        from colorama import Fore, Style
        
        print(f"\n{'='*60}")
        print(f"  MISSION EVALUATION: {mission.mission_id}")
        print(f"{'='*60}")
        print(f"  Backend:   {mission.backend} ({mission.model})")
        print(f"  Directive: {mission.directive[:80]}...")
        print(f"  Steps:     {mission.total_steps}")
        print(f"{'─'*60}")
        
        # Hallucination Frequency
        hf_color = Fore.GREEN if mission.hallucination_frequency < 10 else (
            Fore.YELLOW if mission.hallucination_frequency < 30 else Fore.RED
        )
        print(f"  {hf_color}Hallucination Frequency (H_f): {mission.hallucination_frequency}%{Style.RESET_ALL}")
        print(f"    ({mission.hallucination_count} invalid actions / {mission.total_steps} total steps)")
        
        if mission.hallucination_count > 0:
            for a in mission.actions:
                if a.is_hallucination:
                    print(f"    {Fore.RED}✗ Step {a.step}: {a.hallucination_reason}{Style.RESET_ALL}")

        # Task Completion
        tc_color = Fore.GREEN if mission.task_completion_rate > 70 else (
            Fore.YELLOW if mission.task_completion_rate > 40 else Fore.RED
        )
        print(f"\n  {tc_color}Task Completion Rate: {mission.task_completion_rate}%{Style.RESET_ALL}")
        print(f"    ({len(mission.discovered_items)} / {len(self.GROUND_TRUTH_ITEMS)} items)")

        if mission.discovered_items:
            print(f"\n  {Fore.GREEN}Discovered:{Style.RESET_ALL}")
            for item in mission.discovered_items:
                print(f"    ✓ {item}")

        if mission.missed_items:
            print(f"\n  {Fore.RED}Missed:{Style.RESET_ALL}")
            for item in mission.missed_items:
                print(f"    ✗ {item}")

        print(f"{'='*60}\n")
