"""
OSINT Live Tool — Web Interface
=================================
Flask-based dashboard for conducting OSINT research through a browser.
Provides real-time mission progress, lead selection, and report viewing.
"""

import json
import os
import sys
import threading
import traceback
from datetime import datetime
from flask import Flask, render_template, request, jsonify, Response
import queue

import config

app = Flask(__name__, template_folder="templates", static_folder="static")


# ── CORS + no-cache middleware ─────────────────────────────
@app.after_request
def add_headers(response):
    response.headers['Access-Control-Allow-Origin'] = '*'
    response.headers['Access-Control-Allow-Methods'] = 'GET, POST, OPTIONS'
    response.headers['Access-Control-Allow-Headers'] = 'Content-Type'
    if 'text/event-stream' not in response.content_type:
        response.headers['Cache-Control'] = 'no-cache'
    return response


# Global state for active missions
active_missions = {}
event_queues = {}


# ── Health Check ──────────────────────────────────────────
@app.route("/api/health")
def health():
    """Health check — verify server is running and backend is configured."""
    backend_ok = False
    backend_error = ""

    try:
        if config.LLM_BACKEND == "anthropic" and config.ANTHROPIC_API_KEY:
            backend_ok = True
        elif config.LLM_BACKEND == "openai" and config.OPENAI_API_KEY:
            backend_ok = True
        elif config.LLM_BACKEND == "ollama":
            backend_ok = True
        else:
            backend_error = f"No API key set for backend '{config.LLM_BACKEND}'"
    except Exception as e:
        backend_error = str(e)

    return jsonify({
        "status": "ok",
        "backend": config.LLM_BACKEND,
        "backend_configured": backend_ok,
        "backend_error": backend_error,
        "model": getattr(config, f'{config.LLM_BACKEND.upper()}_MODEL', 'unknown'),
        "tools_available": {
            "shodan": bool(config.SHODAN_API_KEY),
            "newsapi": bool(config.NEWSAPI_KEY),
            "reddit": bool(config.REDDIT_CLIENT_ID),
            "deepl": bool(config.DEEPL_API_KEY),
            "duckduckgo": True, "gdelt": True, "crtsh": True, "whois": True,
        },
    })


# ── Main Dashboard ────────────────────────────────────────
@app.route("/")
def index():
    """Main dashboard."""
    past_missions = []
    try:
        if os.path.exists(config.LOG_DIR):
            for f in sorted(os.listdir(config.LOG_DIR), reverse=True):
                if f.endswith(".json"):
                    filepath = os.path.join(config.LOG_DIR, f)
                    try:
                        with open(filepath) as fh:
                            data = json.load(fh)
                            past_missions.append({
                                "id": data.get("mission_id", f),
                                "directive": data.get("directive", "Unknown"),
                                "backend": data.get("backend", ""),
                                "start_time": data.get("start_time", ""),
                                "metrics": data.get("metrics", {}),
                                "verification": data.get("verification", {}),
                            })
                    except Exception:
                        pass
    except Exception:
        pass

    backend_warning = ""
    if config.LLM_BACKEND == "anthropic" and not config.ANTHROPIC_API_KEY:
        backend_warning = "ANTHROPIC_API_KEY not set. Run: export ANTHROPIC_API_KEY=sk-ant-your-key"
    elif config.LLM_BACKEND == "openai" and not config.OPENAI_API_KEY:
        backend_warning = "OPENAI_API_KEY not set. Run: export OPENAI_API_KEY=sk-your-key"

    return render_template("index.html",
                           past_missions=past_missions[:20],
                           backend=config.LLM_BACKEND,
                           model=getattr(config, f'{config.LLM_BACKEND.upper()}_MODEL', 'default'),
                           backend_warning=backend_warning)


# ── Start Mission ─────────────────────────────────────────
@app.route("/api/start_mission", methods=["POST", "OPTIONS"])
def start_mission():
    """Start a new OSINT mission."""
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200

    try:
        # Safely parse JSON — force=True handles missing Content-Type
        data = request.get_json(force=True, silent=True)
        if data is None:
            return jsonify({"error": "Invalid or missing JSON body. Send: {\"directive\": \"your research task\"}"}), 400

        directive = data.get("directive", "").strip()
        if not directive:
            return jsonify({"error": "Directive is required"}), 400

        # Pre-flight: check backend before spawning thread
        if config.LLM_BACKEND == "anthropic" and not config.ANTHROPIC_API_KEY:
            return jsonify({
                "error": "ANTHROPIC_API_KEY not configured. Set it in your terminal: export ANTHROPIC_API_KEY=sk-ant-your-key, then restart the server."
            }), 503

        if config.LLM_BACKEND == "openai" and not config.OPENAI_API_KEY:
            return jsonify({
                "error": "OPENAI_API_KEY not configured. Set it in your terminal: export OPENAI_API_KEY=sk-your-key, then restart the server."
            }), 503

        mission_id = f"mission_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        event_queues[mission_id] = queue.Queue()

        def run_in_thread():
            try:
                # Import inside thread to isolate init errors
                from agent import LiveAgent

                agent = LiveAgent(interactive=False)

                def callback(event_type, event_data):
                    try:
                        event_queues[mission_id].put({
                            "type": event_type,
                            "data": event_data
                        })
                    except Exception:
                        pass

                result = agent.run_mission(directive, callback=callback)
                active_missions[mission_id] = result

                event_queues[mission_id].put({
                    "type": "done",
                    "data": {
                        "mission_id": mission_id,
                        "status": "complete",
                        "verification": result.get("verification", {}),
                        "metrics": result.get("metrics", {}),
                    }
                })

            except Exception as e:
                error_msg = f"{type(e).__name__}: {str(e)}"
                print(f"\n[MISSION THREAD ERROR] {error_msg}", file=sys.stderr)
                traceback.print_exc(file=sys.stderr)

                try:
                    event_queues[mission_id].put({
                        "type": "error",
                        "data": {"message": error_msg}
                    })
                    event_queues[mission_id].put({
                        "type": "done",
                        "data": {"mission_id": mission_id, "status": "failed", "error": error_msg}
                    })
                except Exception:
                    pass

        thread = threading.Thread(target=run_in_thread, daemon=True)
        thread.start()

        return jsonify({"mission_id": mission_id, "status": "started"})

    except Exception as e:
        error_msg = f"{type(e).__name__}: {str(e)}"
        print(f"\n[START_MISSION ERROR] {error_msg}", file=sys.stderr)
        traceback.print_exc(file=sys.stderr)
        return jsonify({"error": error_msg}), 500


# ── SSE Event Stream ──────────────────────────────────────
@app.route("/api/mission_events/<mission_id>")
def mission_events(mission_id):
    """Server-sent events stream for mission progress."""
    def generate():
        q = event_queues.get(mission_id)
        if not q:
            yield f"data: {json.dumps({'type': 'error', 'data': {'message': 'Mission not found.'}})}\n\n"
            yield f"data: {json.dumps({'type': 'done', 'data': {'status': 'not_found'}})}\n\n"
            return

        heartbeat_count = 0
        while True:
            try:
                event = q.get(timeout=30)

                try:
                    event_json = json.dumps(event, default=str)
                except (TypeError, ValueError):
                    event_json = json.dumps({
                        "type": event.get("type", "unknown"),
                        "data": {"message": str(event.get("data", ""))}
                    })

                yield f"data: {event_json}\n\n"

                if event.get("type") == "done":
                    break

            except queue.Empty:
                heartbeat_count += 1
                yield f"data: {json.dumps({'type': 'heartbeat', 'data': {'count': heartbeat_count}})}\n\n"

                if heartbeat_count > 20:
                    yield f"data: {json.dumps({'type': 'error', 'data': {'message': 'Mission timed out.'}})}\n\n"
                    yield f"data: {json.dumps({'type': 'done', 'data': {'status': 'timeout'}})}\n\n"
                    break

    return Response(
        generate(),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        }
    )


# ── Other API Endpoints ───────────────────────────────────
@app.route("/api/send_guidance/<mission_id>", methods=["POST", "OPTIONS"])
def send_guidance(mission_id):
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200
    try:
        data = request.get_json(force=True, silent=True) or {}
        return jsonify({"status": "received", "guidance": data.get("guidance", "")})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/mission/<mission_id>")
def get_mission(mission_id):
    try:
        if mission_id in active_missions:
            return jsonify(active_missions[mission_id])
        filepath = os.path.join(config.LOG_DIR, f"{mission_id}.json")
        if os.path.exists(filepath):
            with open(filepath) as f:
                return jsonify(json.load(f))
        return jsonify({"error": "Mission not found"}), 404
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/missions")
def list_missions():
    try:
        missions = []
        if os.path.exists(config.LOG_DIR):
            for f in sorted(os.listdir(config.LOG_DIR), reverse=True):
                if f.endswith(".json"):
                    filepath = os.path.join(config.LOG_DIR, f)
                    try:
                        with open(filepath) as fh:
                            data = json.load(fh)
                            missions.append({
                                "id": data.get("mission_id", f.replace(".json", "")),
                                "directive": data.get("directive", ""),
                                "start_time": data.get("start_time", ""),
                                "verification": data.get("verification", {}),
                                "metrics": data.get("metrics", {}),
                            })
                    except Exception:
                        pass
        return jsonify(missions)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ── Error Handlers ────────────────────────────────────────
@app.errorhandler(404)
def not_found(e):
    if request.path.startswith("/api/"):
        return jsonify({"error": "Endpoint not found"}), 404
    return render_template("index.html", past_missions=[], backend=config.LLM_BACKEND,
                           model="", backend_warning=""), 404

@app.errorhandler(500)
def server_error(e):
    return jsonify({"error": f"Internal server error: {str(e)}"}), 500

@app.errorhandler(405)
def method_not_allowed(e):
    return jsonify({"error": "Method not allowed"}), 405


# ── Launch ────────────────────────────────────────────────
def run_web_ui():
    """Start the web UI server."""
    os.makedirs(config.LOG_DIR, exist_ok=True)
    os.makedirs(config.REPORT_DIR, exist_ok=True)

    print(f"\n{'='*60}")
    print(f"  🌐 OSINT Live Tool — Web Dashboard")
    print(f"{'='*60}")
    print(f"  URL:     http://{config.WEB_HOST}:{config.WEB_PORT}")
    print(f"  Backend: {config.LLM_BACKEND}")
    print(f"  Model:   {getattr(config, f'{config.LLM_BACKEND.upper()}_MODEL', 'default')}")
    print(f"  Health:  http://{config.WEB_HOST}:{config.WEB_PORT}/api/health")
    print(f"{'='*60}\n")

    if config.LLM_BACKEND == "anthropic" and not config.ANTHROPIC_API_KEY:
        print("  ⚠ WARNING: ANTHROPIC_API_KEY not set!")
        print("    Missions will fail. Set it: export ANTHROPIC_API_KEY=sk-ant-your-key\n")
    elif config.LLM_BACKEND == "openai" and not config.OPENAI_API_KEY:
        print("  ⚠ WARNING: OPENAI_API_KEY not set!\n")

    app.run(
        host=config.WEB_HOST,
        port=config.WEB_PORT,
        debug=config.WEB_DEBUG,
        threaded=True,
        use_reloader=False,
    )


if __name__ == "__main__":
    run_web_ui()
