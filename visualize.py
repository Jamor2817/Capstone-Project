"""
OSINT Cyber Range — Benchmark Visualizer
==========================================
Reads benchmark results (JSON) and generates an interactive HTML dashboard
with charts comparing model performance.

Usage:
    # Auto-detect latest benchmark file
    python visualize.py

    # Specify input file
    python visualize.py --input reports/benchmark_20260217.json

    # Custom output name
    python visualize.py --output my_dashboard.html

Opens the dashboard in your default browser automatically.
"""

import argparse
import glob
import json
import os
import sys
import webbrowser
from collections import defaultdict
from datetime import datetime

import config


def load_results(filepath):
    """Load benchmark results from JSON."""
    with open(filepath, 'r', encoding='utf-8') as f:
        return json.load(f)


def find_latest_benchmark():
    """Find the most recent benchmark JSON in the reports directory."""
    pattern = os.path.join(config.REPORT_DIR, "benchmark_*.json")
    files = glob.glob(pattern)
    if not files:
        return None
    return max(files, key=os.path.getmtime)


def aggregate_by_model(results):
    """Aggregate results by model, computing averages and std devs."""
    model_data = defaultdict(lambda: {
        'hf': [], 'tcr': [], 'steps': [], 'runtime': [],
        'step_time': [], 'intel_per_step': [],
        'discovered': [], 'missed': [], 'hallucinations': [],
        'successful_calls': [], 'missions': [],
    })

    for r in results:
        if r.get('hallucination_frequency', -1) < 0:
            continue
        m = r['model']
        model_data[m]['hf'].append(r['hallucination_frequency'])
        model_data[m]['tcr'].append(r['task_completion_rate'])
        model_data[m]['steps'].append(r['total_steps'])
        model_data[m]['runtime'].append(r['total_runtime_sec'])
        model_data[m]['step_time'].append(r.get('avg_step_time_sec', 0))
        model_data[m]['intel_per_step'].append(r.get('intel_per_step', 0))
        model_data[m]['discovered'].append(r.get('discovered_count', 0))
        model_data[m]['missed'].append(r.get('missed_count', 0))
        model_data[m]['hallucinations'].append(r.get('hallucination_count', 0))
        model_data[m]['successful_calls'].append(r.get('successful_tool_calls', 0))
        model_data[m]['missions'].append(r.get('mission_id', ''))

    summary = {}
    for model, d in sorted(model_data.items()):
        avg = lambda lst: round(sum(lst) / len(lst), 2) if lst else 0
        std = lambda lst: round((sum((x - avg(lst))**2 for x in lst) / len(lst))**0.5, 2) if len(lst) > 1 else 0

        summary[model] = {
            'n_runs': len(d['hf']),
            'hf_avg': avg(d['hf']), 'hf_std': std(d['hf']),
            'tcr_avg': avg(d['tcr']), 'tcr_std': std(d['tcr']),
            'steps_avg': avg(d['steps']), 'steps_std': std(d['steps']),
            'runtime_avg': avg(d['runtime']), 'runtime_std': std(d['runtime']),
            'step_time_avg': avg(d['step_time']),
            'intel_per_step_avg': avg(d['intel_per_step']),
            'discovered_avg': avg(d['discovered']),
            'missed_avg': avg(d['missed']),
            'hallucination_avg': avg(d['hallucinations']),
            'successful_calls_avg': avg(d['successful_calls']),
        }

    return summary


def generate_dashboard(results, output_path):
    """Generate an interactive HTML dashboard with Chart.js."""

    summary = aggregate_by_model(results)
    models = list(summary.keys())

    # Prepare chart data
    chart_data = {
        'models': models,
        'hf_avg': [summary[m]['hf_avg'] for m in models],
        'hf_std': [summary[m]['hf_std'] for m in models],
        'tcr_avg': [summary[m]['tcr_avg'] for m in models],
        'tcr_std': [summary[m]['tcr_std'] for m in models],
        'runtime_avg': [summary[m]['runtime_avg'] for m in models],
        'runtime_std': [summary[m]['runtime_std'] for m in models],
        'steps_avg': [summary[m]['steps_avg'] for m in models],
        'step_time_avg': [summary[m]['step_time_avg'] for m in models],
        'intel_per_step_avg': [summary[m]['intel_per_step_avg'] for m in models],
        'discovered_avg': [summary[m]['discovered_avg'] for m in models],
        'missed_avg': [summary[m]['missed_avg'] for m in models],
        'n_runs': [summary[m]['n_runs'] for m in models],
    }

    # Per-run scatter data
    scatter_data = []
    for r in results:
        if r.get('hallucination_frequency', -1) >= 0:
            scatter_data.append({
                'model': r['model'],
                'mission': r.get('mission_id', ''),
                'hf': r['hallucination_frequency'],
                'tcr': r['task_completion_rate'],
                'runtime': r['total_runtime_sec'],
                'steps': r['total_steps'],
            })

    # Color palette
    colors = [
        'rgba(54, 162, 235, 0.8)',   # blue
        'rgba(255, 99, 132, 0.8)',   # red
        'rgba(75, 192, 192, 0.8)',   # teal
        'rgba(255, 159, 64, 0.8)',   # orange
        'rgba(153, 102, 255, 0.8)',  # purple
        'rgba(255, 205, 86, 0.8)',   # yellow
        'rgba(201, 203, 207, 0.8)',  # gray
        'rgba(0, 200, 83, 0.8)',     # green
    ]
    border_colors = [c.replace('0.8', '1') for c in colors]

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>OSINT Cyber Range — Benchmark Dashboard</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
<style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{ font-family: 'Segoe UI', Arial, sans-serif; background: #0f1419; color: #e1e8ed; }}
  .header {{ background: linear-gradient(135deg, #1a2332 0%, #0d1117 100%); padding: 30px 40px; border-bottom: 2px solid #1f4e79; }}
  .header h1 {{ font-size: 28px; color: #58a6ff; margin-bottom: 5px; }}
  .header p {{ color: #8b949e; font-size: 14px; }}
  .stats-bar {{ display: flex; gap: 20px; padding: 20px 40px; background: #161b22; border-bottom: 1px solid #21262d; flex-wrap: wrap; }}
  .stat-card {{ background: #0d1117; border: 1px solid #21262d; border-radius: 8px; padding: 16px 24px; min-width: 150px; }}
  .stat-card .label {{ font-size: 11px; color: #8b949e; text-transform: uppercase; letter-spacing: 1px; }}
  .stat-card .value {{ font-size: 28px; font-weight: 700; color: #58a6ff; margin-top: 4px; }}
  .stat-card .value.green {{ color: #3fb950; }}
  .stat-card .value.red {{ color: #f85149; }}
  .stat-card .value.yellow {{ color: #d29922; }}
  .grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 20px; padding: 20px 40px; }}
  .chart-card {{ background: #161b22; border: 1px solid #21262d; border-radius: 8px; padding: 20px; }}
  .chart-card.full {{ grid-column: 1 / -1; }}
  .chart-card h3 {{ color: #c9d1d9; font-size: 16px; margin-bottom: 15px; padding-bottom: 10px; border-bottom: 1px solid #21262d; }}
  .chart-container {{ position: relative; height: 350px; }}
  .table-section {{ padding: 20px 40px 40px; }}
  table {{ width: 100%; border-collapse: collapse; background: #161b22; border-radius: 8px; overflow: hidden; }}
  th {{ background: #1f4e79; color: white; padding: 12px 16px; text-align: left; font-size: 13px; text-transform: uppercase; letter-spacing: 0.5px; }}
  td {{ padding: 12px 16px; border-bottom: 1px solid #21262d; font-size: 14px; }}
  tr:hover td {{ background: #1c2128; }}
  .good {{ color: #3fb950; font-weight: 600; }}
  .warn {{ color: #d29922; font-weight: 600; }}
  .bad {{ color: #f85149; font-weight: 600; }}
  .raw-section {{ padding: 0 40px 40px; }}
  .raw-section details {{ background: #161b22; border: 1px solid #21262d; border-radius: 8px; padding: 16px; }}
  .raw-section summary {{ cursor: pointer; color: #58a6ff; font-weight: 600; }}
  .raw-section pre {{ margin-top: 10px; font-size: 12px; color: #8b949e; overflow-x: auto; max-height: 400px; }}
  @media (max-width: 900px) {{ .grid {{ grid-template-columns: 1fr; }} }}
</style>
</head>
<body>

<div class="header">
  <h1>OSINT Cyber Range — Benchmark Dashboard</h1>
  <p>Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | Models: {len(models)} | Total Runs: {sum(chart_data['n_runs'])}</p>
</div>

<div class="stats-bar">
  <div class="stat-card">
    <div class="label">Models Tested</div>
    <div class="value">{len(models)}</div>
  </div>
  <div class="stat-card">
    <div class="label">Total Runs</div>
    <div class="value">{sum(chart_data['n_runs'])}</div>
  </div>
  <div class="stat-card">
    <div class="label">Best TCR</div>
    <div class="value green">{max(chart_data['tcr_avg']):.1f}%</div>
  </div>
  <div class="stat-card">
    <div class="label">Best H_f</div>
    <div class="value green">{min(chart_data['hf_avg']):.1f}%</div>
  </div>
  <div class="stat-card">
    <div class="label">Fastest Avg</div>
    <div class="value">{min(chart_data['runtime_avg']):.0f}s</div>
  </div>
</div>

<div class="grid">

  <!-- Chart 1: TCR vs H_f (bar) -->
  <div class="chart-card">
    <h3>Task Completion Rate vs Hallucination Frequency</h3>
    <div class="chart-container"><canvas id="chart_tcr_hf"></canvas></div>
  </div>

  <!-- Chart 2: Runtime Comparison -->
  <div class="chart-card">
    <h3>Total Runtime (seconds)</h3>
    <div class="chart-container"><canvas id="chart_runtime"></canvas></div>
  </div>

  <!-- Chart 3: Steps & Efficiency -->
  <div class="chart-card">
    <h3>Steps Used & Intelligence Per Step</h3>
    <div class="chart-container"><canvas id="chart_efficiency"></canvas></div>
  </div>

  <!-- Chart 4: Discovery Breakdown -->
  <div class="chart-card">
    <h3>Ground Truth: Discovered vs Missed (of 14)</h3>
    <div class="chart-container"><canvas id="chart_discovery"></canvas></div>
  </div>

  <!-- Chart 5: Radar -->
  <div class="chart-card full">
    <h3>Model Comparison Radar</h3>
    <div class="chart-container" style="height:420px;"><canvas id="chart_radar"></canvas></div>
  </div>

</div>

<!-- Data Table -->
<div class="table-section">
  <h3 style="color:#c9d1d9; margin-bottom:15px;">Detailed Results</h3>
  <table>
    <thead>
      <tr>
        <th>Model</th><th>Mission</th><th>Run</th>
        <th>TCR%</th><th>H_f%</th><th>Steps</th>
        <th>Runtime</th><th>Sec/Step</th><th>Intel/Step</th>
      </tr>
    </thead>
    <tbody>
""" + "".join(
    f"""      <tr>
        <td>{r['model']}</td><td>{r.get('mission_id','')}</td><td>{r.get('run','')}</td>
        <td class="{'good' if r['task_completion_rate']>75 else 'warn' if r['task_completion_rate']>50 else 'bad'}">{r['task_completion_rate']:.1f}%</td>
        <td class="{'good' if r['hallucination_frequency']<10 else 'warn' if r['hallucination_frequency']<25 else 'bad'}">{r['hallucination_frequency']:.1f}%</td>
        <td>{r['total_steps']}</td>
        <td>{r['total_runtime_sec']:.1f}s</td>
        <td>{r.get('avg_step_time_sec',0):.1f}s</td>
        <td>{r.get('intel_per_step',0):.3f}</td>
      </tr>\n"""
    for r in results if r.get('hallucination_frequency', -1) >= 0
) + f"""    </tbody>
  </table>
</div>

<!-- Raw JSON -->
<div class="raw-section">
  <details>
    <summary>Raw Benchmark Data (JSON)</summary>
    <pre>{json.dumps(results, indent=2)}</pre>
  </details>
</div>

<script>
const COLORS = {json.dumps(colors)};
const BORDERS = {json.dumps(border_colors)};
const MODELS = {json.dumps(chart_data['models'])};

// Chart defaults
Chart.defaults.color = '#8b949e';
Chart.defaults.borderColor = '#21262d';

// 1. TCR vs H_f
new Chart(document.getElementById('chart_tcr_hf'), {{
  type: 'bar',
  data: {{
    labels: MODELS,
    datasets: [
      {{
        label: 'Task Completion Rate (%)',
        data: {json.dumps(chart_data['tcr_avg'])},
        backgroundColor: 'rgba(63, 185, 80, 0.7)',
        borderColor: 'rgba(63, 185, 80, 1)',
        borderWidth: 1,
      }},
      {{
        label: 'Hallucination Freq (%)',
        data: {json.dumps(chart_data['hf_avg'])},
        backgroundColor: 'rgba(248, 81, 73, 0.7)',
        borderColor: 'rgba(248, 81, 73, 1)',
        borderWidth: 1,
      }},
    ]
  }},
  options: {{
    responsive: true, maintainAspectRatio: false,
    plugins: {{ legend: {{ position: 'top' }} }},
    scales: {{ y: {{ beginAtZero: true, max: 100, title: {{ display: true, text: 'Percentage' }} }} }}
  }}
}});

// 2. Runtime
new Chart(document.getElementById('chart_runtime'), {{
  type: 'bar',
  data: {{
    labels: MODELS,
    datasets: [{{
      label: 'Avg Runtime (sec)',
      data: {json.dumps(chart_data['runtime_avg'])},
      backgroundColor: COLORS.slice(0, MODELS.length),
      borderColor: BORDERS.slice(0, MODELS.length),
      borderWidth: 1,
    }}]
  }},
  options: {{
    responsive: true, maintainAspectRatio: false,
    plugins: {{ legend: {{ display: false }} }},
    scales: {{ y: {{ beginAtZero: true, title: {{ display: true, text: 'Seconds' }} }} }}
  }}
}});

// 3. Efficiency
new Chart(document.getElementById('chart_efficiency'), {{
  type: 'bar',
  data: {{
    labels: MODELS,
    datasets: [
      {{
        label: 'Avg Steps Used',
        data: {json.dumps(chart_data['steps_avg'])},
        backgroundColor: 'rgba(54, 162, 235, 0.7)',
        borderColor: 'rgba(54, 162, 235, 1)',
        borderWidth: 1,
        yAxisID: 'y',
      }},
      {{
        label: 'Intel Items / Step',
        data: {json.dumps(chart_data['intel_per_step_avg'])},
        backgroundColor: 'rgba(255, 205, 86, 0.7)',
        borderColor: 'rgba(255, 205, 86, 1)',
        borderWidth: 1,
        yAxisID: 'y1',
      }},
    ]
  }},
  options: {{
    responsive: true, maintainAspectRatio: false,
    plugins: {{ legend: {{ position: 'top' }} }},
    scales: {{
      y: {{ beginAtZero: true, position: 'left', title: {{ display: true, text: 'Steps' }} }},
      y1: {{ beginAtZero: true, position: 'right', title: {{ display: true, text: 'Items/Step' }}, grid: {{ drawOnChartArea: false }} }},
    }}
  }}
}});

// 4. Discovery
new Chart(document.getElementById('chart_discovery'), {{
  type: 'bar',
  data: {{
    labels: MODELS,
    datasets: [
      {{
        label: 'Discovered',
        data: {json.dumps(chart_data['discovered_avg'])},
        backgroundColor: 'rgba(63, 185, 80, 0.7)',
        borderColor: 'rgba(63, 185, 80, 1)',
        borderWidth: 1,
      }},
      {{
        label: 'Missed',
        data: {json.dumps(chart_data['missed_avg'])},
        backgroundColor: 'rgba(248, 81, 73, 0.7)',
        borderColor: 'rgba(248, 81, 73, 1)',
        borderWidth: 1,
      }},
    ]
  }},
  options: {{
    responsive: true, maintainAspectRatio: false,
    plugins: {{ legend: {{ position: 'top' }} }},
    scales: {{ x: {{ stacked: true }}, y: {{ stacked: true, beginAtZero: true, max: 14, title: {{ display: true, text: 'Ground Truth Items' }} }} }}
  }}
}});

// 5. Radar
const radarDatasets = MODELS.map((model, i) => ({{
  label: model,
  data: [
    {json.dumps(chart_data['tcr_avg'])}[i],
    100 - {json.dumps(chart_data['hf_avg'])}[i],
    Math.min(100, ({json.dumps(chart_data['intel_per_step_avg'])}[i] / 1.0) * 100),
    Math.min(100, (1 - {json.dumps(chart_data['steps_avg'])}[i] / 25) * 100),
    Math.min(100, (1 - Math.min({json.dumps(chart_data['runtime_avg'])}[i], 600) / 600) * 100),
  ],
  backgroundColor: COLORS[i % COLORS.length].replace('0.8', '0.15'),
  borderColor: BORDERS[i % BORDERS.length],
  borderWidth: 2,
  pointBackgroundColor: BORDERS[i % BORDERS.length],
}}));

new Chart(document.getElementById('chart_radar'), {{
  type: 'radar',
  data: {{
    labels: ['Task Completion', 'Accuracy (100-H_f)', 'Intel Efficiency', 'Step Efficiency', 'Speed'],
    datasets: radarDatasets,
  }},
  options: {{
    responsive: true, maintainAspectRatio: false,
    scales: {{ r: {{ beginAtZero: true, max: 100, ticks: {{ stepSize: 20 }} }} }},
    plugins: {{ legend: {{ position: 'right' }} }},
  }}
}});
</script>

</body>
</html>"""

    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(html)

    return output_path


def main():
    parser = argparse.ArgumentParser(description="Generate benchmark dashboard")
    parser.add_argument('--input', type=str, default=None, help='Benchmark JSON file path')
    parser.add_argument('--output', type=str, default=None, help='Output HTML file path')
    parser.add_argument('--no-open', action='store_true', help="Don't auto-open in browser")

    args = parser.parse_args()

    # Find input
    input_path = args.input
    if not input_path:
        input_path = find_latest_benchmark()
        if not input_path:
            print("No benchmark results found in reports/. Run benchmarks first:")
            print("  python run_benchmark.py --models qwen2.5:7b")
            sys.exit(1)

    print(f"  Loading: {input_path}")
    results = load_results(input_path)
    print(f"  Found {len(results)} result entries")

    # Generate
    output_path = args.output or os.path.join(config.REPORT_DIR, "dashboard.html")
    generate_dashboard(results, output_path)
    print(f"  Dashboard generated: {output_path}")

    # Open in browser
    if not args.no_open:
        abs_path = os.path.abspath(output_path)
        url = f"file:///{abs_path}" if sys.platform == 'win32' else f"file://{abs_path}"
        print(f"  Opening in browser...")
        webbrowser.open(url)


if __name__ == '__main__':
    main()
