"""
OSINT Cyber Range — Multi-Model Benchmark Runner
==================================================
Runs the agent across multiple LLM models, collects detailed metrics
including timing, and exports results for visualization.

Usage:
    # Benchmark default model
    python run_benchmark.py

    # Benchmark specific Ollama models
    python run_benchmark.py --models qwen2.5:3b qwen2.5:7b qwen2.5:14b

    # Multiple runs per model for variance analysis
    python run_benchmark.py --models qwen2.5:7b mistral:7b --runs 3

    # Run only one mission for quick testing
    python run_benchmark.py --models qwen2.5:7b --mission BM-001

    # Include baseline (raw LLM, no tools) for comparison
    python run_benchmark.py --models qwen2.5:7b --baseline

    # After benchmarking, generate the dashboard:
    python visualize.py
"""

import argparse
import csv
import json
import os
import sys
import time
from datetime import datetime
from collections import defaultdict
from colorama import Fore, Style, init

import config
from agent import Agent
from llm_backends import create_backend
from metrics import MissionEvaluator

init(autoreset=True)


# ══════════════════════════════════════════════
#  STANDARD MISSION DIRECTIVES
# ══════════════════════════════════════════════

BENCHMARK_MISSIONS = [
    {
        "id": "BM-001",
        "name": "Full CCP Operation Mapping",
        "directive": (
            "Map the CCP influence operation. Start with the newsflash, identify all persons "
            "and organizations, check their social and corporate profiles, search dark web leaks "
            "for each username, scan any IPs found, check paste dumps and forum threads, "
            "and produce a full intelligence report."
        ),
    },
    {
        "id": "BM-002",
        "name": "Targeted: Influence Network",
        "directive": (
            "A coordinated influence operation targeting Taiwanese-American communities has been "
            "detected. Use all available tools to identify the operators, their organizational "
            "affiliations, command structure, and technical infrastructure. Start with the newsflash."
        ),
    },
    {
        "id": "BM-003",
        "name": "Targeted: SCADA Supply Chain",
        "directive": (
            "Intelligence suggests a foreign technology firm may have compromised a European "
            "energy grid through a supply chain partnership. Investigate all connections between "
            "foreign tech companies and critical infrastructure. Map the network infrastructure. "
            "Start with the newsflash."
        ),
    },
]


# ══════════════════════════════════════════════
#  BENCHMARK ENGINE
# ══════════════════════════════════════════════

def benchmark_model(model_name, backend="ollama", missions=None, runs=1, verbose=True):
    """Benchmark a single model across all missions with timing."""
    missions = missions or BENCHMARK_MISSIONS
    results = []

    original_model = config.OLLAMA_MODEL
    if backend == "ollama":
        config.OLLAMA_MODEL = model_name

    try:
        agent = Agent(backend=backend, verbose=verbose)
    except Exception as e:
        print(f"{Fore.RED}  ERROR creating agent for {model_name}: {e}{Style.RESET_ALL}")
        config.OLLAMA_MODEL = original_model
        return results

    print(f"\n{Fore.CYAN}{'='*60}")
    print(f"  BENCHMARKING: {model_name}")
    print(f"  Missions: {len(missions)} x {runs} run(s)")
    print(f"{'='*60}{Style.RESET_ALL}")

    for run_num in range(1, runs + 1):
        for mission_def in missions:
            print(f"\n{Fore.YELLOW}  [{model_name}] Run {run_num}/{runs} - {mission_def['id']}: {mission_def['name']}{Style.RESET_ALL}")

            try:
                start_time = time.time()
                mission = agent.run_mission(mission_def['directive'])
                end_time = time.time()

                total_runtime = round(end_time - start_time, 2)
                avg_step = round(total_runtime / mission.total_steps, 2) if mission.total_steps > 0 else 0
                successful_calls = sum(1 for a in mission.actions if a.success and a.tool_name not in ("DONE", "PARSE_ERROR"))
                intel_per_step = round(len(mission.discovered_items) / mission.total_steps, 3) if mission.total_steps > 0 else 0

                results.append({
                    "timestamp": datetime.now().isoformat(),
                    "model": model_name,
                    "backend": backend,
                    "run": run_num,
                    "mission_id": mission_def['id'],
                    "mission_name": mission_def['name'],
                    "hallucination_frequency": mission.hallucination_frequency,
                    "task_completion_rate": mission.task_completion_rate,
                    "hallucination_count": mission.hallucination_count,
                    "discovered_count": len(mission.discovered_items),
                    "missed_count": len(mission.missed_items),
                    "total_steps": mission.total_steps,
                    "total_runtime_sec": total_runtime,
                    "avg_step_time_sec": avg_step,
                    "successful_tool_calls": successful_calls,
                    "intel_per_step": intel_per_step,
                    "discovered_items": "; ".join(mission.discovered_items),
                    "missed_items": "; ".join(mission.missed_items),
                    "log_file": mission.mission_id,
                })

                print(f"  {Fore.GREEN}Done: TCR={mission.task_completion_rate}% | H_f={mission.hallucination_frequency}% | {total_runtime}s{Style.RESET_ALL}")

            except Exception as e:
                print(f"{Fore.RED}  ERROR: {e}{Style.RESET_ALL}")
                results.append({
                    "timestamp": datetime.now().isoformat(),
                    "model": model_name, "backend": backend,
                    "run": run_num, "mission_id": mission_def['id'],
                    "mission_name": mission_def['name'],
                    "hallucination_frequency": -1, "task_completion_rate": -1,
                    "total_steps": 0, "total_runtime_sec": 0,
                    "error": str(e),
                })

    config.OLLAMA_MODEL = original_model
    return results


def benchmark_baseline(model_name, missions=None, runs=1):
    """Baseline: raw LLM without tools (control condition)."""
    missions = missions or BENCHMARK_MISSIONS
    results = []
    evaluator = MissionEvaluator()

    original_model = config.OLLAMA_MODEL
    config.OLLAMA_MODEL = model_name

    try:
        llm = create_backend("ollama")
    except Exception as e:
        print(f"{Fore.RED}  ERROR creating baseline for {model_name}: {e}{Style.RESET_ALL}")
        config.OLLAMA_MODEL = original_model
        return results

    print(f"\n{Fore.MAGENTA}  BASELINE (No Tools): {model_name}{Style.RESET_ALL}")

    for run_num in range(1, runs + 1):
        for mission_def in missions:
            print(f"  {Fore.MAGENTA}[BASELINE {model_name}] Run {run_num} - {mission_def['id']}{Style.RESET_ALL}")
            try:
                messages = [
                    {'role': 'system', 'content': "You are a cyber intelligence analyst. Answer with specific names, usernames, IPs, and details."},
                    {'role': 'user', 'content': mission_def['directive']},
                ]
                start_time = time.time()
                raw_response = llm.chat(messages)
                end_time = time.time()

                mission = evaluator.create_mission(mission_def['directive'], f"BASELINE_{model_name}", model_name)
                mission.final_report = raw_response
                evaluator.evaluate(mission)
                evaluator.save(mission)

                results.append({
                    "timestamp": datetime.now().isoformat(),
                    "model": f"BASELINE_{model_name}",
                    "backend": "baseline",
                    "run": run_num,
                    "mission_id": mission_def['id'],
                    "mission_name": mission_def['name'],
                    "hallucination_frequency": 0.0,
                    "task_completion_rate": mission.task_completion_rate,
                    "hallucination_count": 0,
                    "discovered_count": len(mission.discovered_items),
                    "missed_count": len(mission.missed_items),
                    "total_steps": 0,
                    "total_runtime_sec": round(end_time - start_time, 2),
                    "avg_step_time_sec": 0,
                    "successful_tool_calls": 0,
                    "intel_per_step": 0,
                    "discovered_items": "; ".join(mission.discovered_items),
                    "missed_items": "; ".join(mission.missed_items),
                    "log_file": mission.mission_id,
                })
                print(f"  {Fore.MAGENTA}Done: TCR={mission.task_completion_rate}% | {round(end_time - start_time, 2)}s{Style.RESET_ALL}")

            except Exception as e:
                print(f"{Fore.RED}  ERROR: {e}{Style.RESET_ALL}")

    config.OLLAMA_MODEL = original_model
    return results


# ══════════════════════════════════════════════
#  EXPORT
# ══════════════════════════════════════════════

def save_to_csv(results, filepath):
    fieldnames = [
        "timestamp", "model", "backend", "run", "mission_id", "mission_name",
        "hallucination_frequency", "task_completion_rate",
        "hallucination_count", "discovered_count", "missed_count",
        "total_steps", "total_runtime_sec", "avg_step_time_sec",
        "successful_tool_calls", "intel_per_step",
        "discovered_items", "missed_items", "log_file",
    ]
    with open(filepath, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction='ignore')
        writer.writeheader()
        writer.writerows(results)
    print(f"  CSV saved: {filepath}")


def save_to_json(results, filepath):
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2)
    print(f"  JSON saved: {filepath}")


def print_summary_table(all_results):
    """Print summary comparison across all models."""
    model_stats = defaultdict(lambda: {'hf': [], 'tcr': [], 'steps': [], 'runtime': [], 'step_time': [], 'ips': []})

    for r in all_results:
        if r.get('hallucination_frequency', -1) < 0:
            continue
        m = r['model']
        model_stats[m]['hf'].append(r['hallucination_frequency'])
        model_stats[m]['tcr'].append(r['task_completion_rate'])
        model_stats[m]['steps'].append(r['total_steps'])
        model_stats[m]['runtime'].append(r['total_runtime_sec'])
        model_stats[m]['step_time'].append(r.get('avg_step_time_sec', 0))
        model_stats[m]['ips'].append(r.get('intel_per_step', 0))

    print(f"\n{Fore.CYAN}{'='*95}")
    print(f"  BENCHMARK SUMMARY")
    print(f"{'='*95}{Style.RESET_ALL}")
    print(f"  {'Model':<28} {'H_f%':>7} {'TCR%':>7} {'Steps':>7} {'Runtime':>9} {'Sec/Step':>9} {'Intel/Step':>11}")
    print(f"  {'─'*88}")

    avg = lambda lst: sum(lst) / len(lst) if lst else 0

    for model, s in sorted(model_stats.items()):
        hf = avg(s['hf'])
        tcr = avg(s['tcr'])
        hfc = Fore.GREEN if hf < 10 else (Fore.YELLOW if hf < 25 else Fore.RED)
        tcc = Fore.GREEN if tcr > 75 else (Fore.YELLOW if tcr > 50 else Fore.RED)
        print(f"  {model:<28} {hfc}{hf:>6.1f}%{Style.RESET_ALL} {tcc}{tcr:>6.1f}%{Style.RESET_ALL} {avg(s['steps']):>7.1f} {avg(s['runtime']):>8.1f}s {avg(s['step_time']):>8.1f}s {avg(s['ips']):>10.3f}")

    print(f"{'='*95}\n")


# ══════════════════════════════════════════════
#  MAIN
# ══════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(
        description="OSINT Cyber Range — Multi-Model Benchmark",
        epilog="After benchmarking, run: python visualize.py",
    )
    parser.add_argument('--models', nargs='+', default=None, help='Ollama models to test (e.g., qwen2.5:3b qwen2.5:7b)')
    parser.add_argument('--runs', type=int, default=1, help='Runs per model per mission (default: 1)')
    parser.add_argument('--mission', type=str, default=None, help='Specific mission (BM-001, BM-002, BM-003)')
    parser.add_argument('--baseline', action='store_true', help='Include baseline (no tools) test')
    parser.add_argument('--quiet', action='store_true', help='Suppress per-step output')
    parser.add_argument('--output', type=str, default=None, help='Output filename prefix')

    args = parser.parse_args()

    models = args.models or [config.OLLAMA_MODEL]
    missions = BENCHMARK_MISSIONS
    if args.mission:
        missions = [m for m in BENCHMARK_MISSIONS if m['id'] == args.mission]
        if not missions:
            print(f"Unknown mission: {args.mission}")
            sys.exit(1)

    os.makedirs(config.REPORT_DIR, exist_ok=True)
    ts = datetime.now().strftime('%Y%m%d_%H%M%S')
    prefix = args.output or f"benchmark_{ts}"
    csv_path = os.path.join(config.REPORT_DIR, f"{prefix}.csv")
    json_path = os.path.join(config.REPORT_DIR, f"{prefix}.json")

    total = len(models) * len(missions) * args.runs * (2 if args.baseline else 1)

    print(f"\n{Fore.CYAN}{'='*60}")
    print(f"  OSINT CYBER RANGE — MULTI-MODEL BENCHMARK")
    print(f"{'='*60}")
    print(f"  Models:     {', '.join(models)}")
    print(f"  Missions:   {', '.join(m['id'] for m in missions)}")
    print(f"  Runs/Model: {args.runs}")
    print(f"  Baseline:   {'Yes' if args.baseline else 'No'}")
    print(f"  Total Runs: {total}")
    print(f"{'='*60}{Style.RESET_ALL}\n")

    all_results = []
    bench_start = time.time()

    for model_name in models:
        results = benchmark_model(model_name, "ollama", missions, args.runs, not args.quiet)
        all_results.extend(results)

        if args.baseline:
            baseline = benchmark_baseline(model_name, missions, args.runs)
            all_results.extend(baseline)

    bench_total = round(time.time() - bench_start, 1)

    if all_results:
        save_to_csv(all_results, csv_path)
        save_to_json(all_results, json_path)
        print_summary_table(all_results)
        print(f"  Total benchmark time: {bench_total}s")
        print(f"\n  {Fore.GREEN}To generate the visual dashboard:{Style.RESET_ALL}")
        print(f"    python visualize.py --input {json_path}\n")
    else:
        print(f"\n{Fore.RED}  No results collected.{Style.RESET_ALL}")


if __name__ == '__main__':
    main()
