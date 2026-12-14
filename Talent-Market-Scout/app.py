"""Local, single-user web interface. Run with python app.py."""

import argparse
import json
import os
import secrets
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlparse
from dotenv import load_dotenv
from langgraph.types import Command
from scout.agent import LiveModel, build_graph, model_error
from scout.practice import PracticeModel, practice_fetch
from scout.report import markdown

load_dotenv()
ROOT = Path(__file__).resolve().parent
KEYS = ("GROQ_API_KEY", "ADZUNA_APP_ID", "ADZUNA_APP_KEY")
runs = {}


def process(data):
    action = data.get("action")
    for token, run in list(runs.items()):
        if time.monotonic() - run[1] > 3600:
            del runs[token]
    if action == "start":
        mode = data.get("mode")
        request = str(data.get("request", "")).strip()
        if not request or len(request) > 1500:
            raise ValueError("Enter a hiring request of 1–1500 characters.")
        if mode == "practice":
            if request not in ("Data Analyst, Bangalore", "Engineer, Texas"):
                raise ValueError("Choose a practice scenario.")
            graph = build_graph(PracticeModel(), practice_fetch, demo=True)
        elif mode == "live":
            missing = [k for k in KEYS if not os.getenv(k)]
            if missing:
                raise ValueError(
                    "Add these settings to .env and restart: " + ", ".join(missing)
                )
            graph = build_graph(LiveModel())
        else:
            raise ValueError("Select live or practice mode.")
        token = secrets.token_urlsafe(24)
        payload = {"request": request}
    elif action == "resume":
        token = data.get("token", "")
        if token not in runs:
            raise ValueError("This run expired. Start a new request.")
        graph = runs[token][0]
        answers = data.get("answers")
        if not isinstance(answers, list) or not all(
            isinstance(a, str) and 0 < len(a.strip()) <= 1500 for a in answers
        ):
            raise ValueError("Please answer each question in 11500 characters.")
        payload = Command(resume=answers)
    else:
        raise ValueError("Unknown action.")
    result = graph.invoke(payload, {"configurable": {"thread_id": token}})
    if result.get("__interrupt__"):
        runs[token] = (graph, time.monotonic())
        return dict(token=token, questions=result["__interrupt__"][0].value)
    runs.pop(token, None)
    return dict(brief=result["brief"], markdown=markdown(result["brief"]))


class Handler(BaseHTTPRequestHandler):
    def send(self, status, mime, body):
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/":
            self.send(200, "text/html", (ROOT / "index.html").read_bytes())
        else:
            self.send_error(404)

    def do_POST(self):
        host = self.headers.get("Host", "")
        origin = self.headers.get("Origin", "")
        if (
            self.path != "/run"
            or host
            not in (
                f"localhost:{self.server.server_port}",
                f"127.0.0.1:{self.server.server_port}",
            )
            or (origin and urlparse(origin).netloc != host)
        ):
            self.send_error(403)
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 16000:
                raise ValueError("Invalid request size.")
            data = json.loads(self.rfile.read(size))
            result, status = process(data), 200
        except ValueError as e:
            result, status = {"error": str(e)[:240]}, 400
        except Exception as exc:
            result, status = {"error": model_error(exc)}, 502
        self.send(status, "application/json", json.dumps(result).encode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8000)
    port = parser.parse_args().port
    with HTTPServer(("127.0.0.1", port), Handler) as server:
        print(f"Open http://localhost:{server.server_port}", flush=True)
        server.serve_forever()
