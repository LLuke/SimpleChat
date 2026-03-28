# SimpleChat - A simple chat interface for openai compatible API interface
# Copyright (C) 2024  SimpleChat Contributors
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Affero General Public License for more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

import os
import json
import requests
from flask import Flask, render_template, request, Response, stream_with_context

from config import CONFIG

# Configuration: defaults -> config.toml -> environment variables
# Environment variable overrides only apply when environ_override=true in config.toml
API_BASE_URL = CONFIG["simplechat"]["api_base_url"]
API_MODEL = CONFIG["simplechat"]["api_model"]
API_KEY = CONFIG["simplechat"]["api_key"]

LOG_DIR = CONFIG["logging"]["log_dir"]
LOG_FILE = CONFIG["logging"]["log_file"]
LOG_MAX_SIZE_MB = CONFIG["logging"].get("max_size_mb", 4)

LOG_PATH = os.path.join(LOG_DIR, LOG_FILE)


def rotate_log_if_needed():
    if os.path.exists(LOG_PATH):
        size_bytes = os.path.getsize(LOG_PATH)
        size_mb = size_bytes / (1024 * 1024)
        if size_mb > LOG_MAX_SIZE_MB:
            import shutil
            import time

            timestamp = int(time.time() * 1000)
            rotated_path = LOG_PATH + f".{timestamp}"
            shutil.move(LOG_PATH, rotated_path)
            print(f"[SimpleChat] Log rotated to {rotated_path}")


app = Flask(__name__)

print(f"[SimpleChat] API_BASE_URL: {API_BASE_URL}")
print(f"[SimpleChat] API_MODEL: {API_MODEL}")
print(
    f"[SimpleChat] API_KEY: {API_KEY[:10]}..."
    if len(API_KEY) > 10
    else f"[SimpleChat] API_KEY: {API_KEY}"
)
print(f"[SimpleChat] Logging to: {LOG_PATH}")


def log_json(data):
    os.makedirs(LOG_DIR, exist_ok=True)
    rotate_log_if_needed()
    with open(LOG_PATH, "a") as f:
        f.write(json.dumps(data) + "\n")


@app.route("/")
def index():
    return render_template("index.html", api_base=API_BASE_URL, api_model=API_MODEL)


@app.route("/chat", methods=["POST"])
def chat():
    data = request.json
    messages = data.get("messages", [])

    if not messages:
        return Response(
            f'data: {{"error": "No messages provided"}}\n\n',
            mimetype="text/event-stream",
            headers={"Cache-Control": "no-cache", "Connection": "keep-alive"},
        )

    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
    }

    payload = {
        "model": API_MODEL,
        "messages": messages,
        "stream": True,
    }

    def generate():
        try:
            print(f"[SimpleChat] Sending request to {API_BASE_URL}/chat/completions")
            print(
                f"[SimpleChat] Payload: model={API_MODEL}, messages_count={len(messages)}"
            )

            log_json(
                {
                    "type": "request",
                    "url": f"{API_BASE_URL}/chat/completions",
                    "headers": {
                        k: v if k != "Authorization" else "[REDACTED]"
                        for k, v in headers.items()
                    },
                    "payload": payload,
                }
            )

            resp = requests.post(
                f"{API_BASE_URL}/chat/completions",
                headers=headers,
                json=payload,
                stream=True,
                timeout=120,
            )
            print(f"[SimpleChat] Response status: {resp.status_code}")

            log_json(
                {
                    "type": "response",
                    "status_code": resp.status_code,
                    "headers": dict(resp.headers),
                }
            )

            log_json(
                {"type": "start", "model": API_MODEL, "messages_count": len(messages)}
            )
            resp.raise_for_status()
            chunk_count = 0
            for chunk in resp.iter_lines():
                if chunk:
                    chunk_count += 1
                    line = chunk.decode("utf-8")
                    if line.startswith("data: ") and line != "data: [DONE]":
                        try:
                            data = json.loads(line[6:])
                            log_json({"chunk": chunk_count, "data": data})
                        except:
                            log_json({"chunk": chunk_count, "raw": line})
                    if line.startswith("data: "):
                        yield line + "\n\n"
            log_json({"type": "complete", "total_chunks": chunk_count})
            print(f"[SimpleChat] Stream complete, total chunks: {chunk_count}")
        except requests.exceptions.ConnectionError as e:
            print(f"[SimpleChat] ERROR: Connection failed - {e}")
            print(f"[SimpleChat] ERROR: Could not connect to {API_BASE_URL}")
            log_json({"type": "error", "error": "Connection failed", "detail": str(e)})
            yield f'data: {{"error": "Connection failed: {API_BASE_URL} - {str(e)}"}}\n\n'
        except requests.exceptions.Timeout as e:
            print(f"[SimpleChat] ERROR: Timeout - {e}")
            log_json({"type": "error", "error": "Timeout", "detail": str(e)})
            yield f'data: {{"error": "Timeout: {str(e)}"}}\n\n'
        except requests.exceptions.HTTPError as e:
            print(f"[SimpleChat] HTTP Error: {e}")
            print(f"[SimpleChat] Response: {e.response.text if e.response else 'None'}")
            log_json(
                {
                    "type": "error",
                    "error": "HTTP",
                    "status": e.response.status_code if e.response else None,
                    "detail": str(e),
                }
            )
            status = e.response.status_code if e.response else "Unknown"
            yield f'data: {{"error": "HTTP {status}: {str(e)}"}}\n\n'
        except Exception as e:
            print(f"[SimpleChat] ERROR: {type(e).__name__}: {e}")
            log_json({"type": "error", "error": type(e).__name__, "detail": str(e)})
            yield f'data: {{"error": "{str(e)}"}}\n\n'

    return Response(
        stream_with_context(generate()),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        },
    )


if __name__ == "__main__":
    host = CONFIG["server"]["host"]
    port = CONFIG["server"]["port"]
    app.run(host=host, port=port, debug=True)
