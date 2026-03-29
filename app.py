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
_api_base_url = CONFIG["simplechat"]["api_base_url"]
_api_model = CONFIG["simplechat"]["api_model"]
_api_key = CONFIG["simplechat"]["api_key"]
_request_timeout = CONFIG["simplechat"].get("request_timeout", 120)


def get_request_timeout():
    return _request_timeout


def get_api_base_url():
    return _api_base_url


def get_api_model():
    return _api_model


def get_api_key():
    return _api_key


def set_api_base_url(url):
    global _api_base_url
    if url and isinstance(url, str):
        url = url.strip()
        if url.startswith("http://") or url.startswith("https://"):
            _api_base_url = url.rstrip("/")
            return True
    return False


def set_api_key(key):
    global _api_key
    if key and isinstance(key, str):
        _api_key = key.strip()
        return True
    return False


def set_api_model(model):
    global _api_model
    if model and isinstance(model, str):
        _api_model = model.strip()
        return True
    return False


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

print(f"[SimpleChat] API_BASE_URL: {get_api_base_url()}")
print(f"[SimpleChat] API_MODEL: {get_api_model()}")
print(
    f"[SimpleChat] API_KEY: {get_api_key()[:10]}..."
    if len(get_api_key()) > 10
    else f"[SimpleChat] API_KEY: {get_api_key()}"
)
print(f"[SimpleChat] Logging to: {LOG_PATH}")


def log_json(data):
    try:
        json_str = json.dumps(data)
    except Exception:
        json_str = json.dumps({"type": "log_error", "data": str(data)[:500]})
    try:
        os.makedirs(LOG_DIR, exist_ok=True)
        rotate_log_if_needed()
        with open(LOG_PATH, "a") as f:
            f.write(json_str + "\n")
    except Exception:
        pass


def safe_headers(headers):
    if headers is None:
        return {}
    try:
        return dict(headers)
    except Exception:
        return {str(k): str(v) for k, v in headers.items()}


def http_version(resp):
    try:
        v = getattr(getattr(resp, "raw", None), "version", None)
        if v == 11:
            return "HTTP/1.1"
        elif v == 20:
            return "HTTP/2"
        elif v:
            return f"HTTP/{v}"
    except Exception:
        pass
    return "HTTP/1.1"


REQUEST_PROTOCOL = "requests-default"


@app.route("/")
def index():
    return render_template(
        "index.html", api_base=get_api_base_url(), api_model=get_api_model()
    )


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
        "Authorization": f"Bearer {get_api_key()}",
        "Content-Type": "application/json",
    }

    payload = {
        "model": get_api_model(),
        "messages": messages,
        "stream": True,
    }

    def generate():
        try:
            print(
                f"[SimpleChat] Sending request to {get_api_base_url()}/chat/completions"
            )
            print(
                f"[SimpleChat] Payload: model={get_api_model()}, messages_count={len(messages)}"
            )

            request_url = f"{get_api_base_url()}/chat/completions"
            log_json(
                {
                    "type": "request",
                    "http": {
                        "method": "POST",
                        "url": request_url,
                        "version": REQUEST_PROTOCOL,
                    },
                    "headers": {
                        k: v if k != "Authorization" else "[REDACTED]"
                        for k, v in headers.items()
                    },
                    "payload": payload,
                }
            )

            resp = requests.post(
                f"{get_api_base_url()}/chat/completions",
                headers=headers,
                json=payload,
                stream=True,
                timeout=get_request_timeout(),
            )
            print(f"[SimpleChat] Response status: {resp.status_code}")

            log_json(
                {
                    "type": "response",
                    "http": {
                        "version": http_version(resp),
                        "status_code": resp.status_code,
                        "reason": resp.reason,
                    },
                    "headers": safe_headers(resp.headers),
                }
            )

            log_json(
                {
                    "type": "start",
                    "model": get_api_model(),
                    "messages_count": len(messages),
                }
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
            print(f"[SimpleChat] ERROR: Could not connect to {get_api_base_url()}")
            log_json({"type": "error", "error": "Connection failed", "detail": str(e)})
            yield f'data: {{"error": "Connection failed: {get_api_base_url()} - {str(e)}"}}\n\n'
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


def validate_api_url(url):
    if not url or not isinstance(url, str):
        return False, "URL is required"
    url = url.strip()
    if not url.startswith("http://") and not url.startswith("https://"):
        return False, "URL must start with http:// or https://"
    if len(url) > 500:
        return False, "URL too long"
    return True, url.rstrip("/")


@app.route("/config", methods=["GET"])
def get_config():
    return json.dumps(
        {
            "api_base_url": get_api_base_url(),
            "api_model": get_api_model(),
            "request_timeout": get_request_timeout(),
        }
    )


@app.route("/config", methods=["POST"])
def set_config():
    data = request.json
    result = {"success": False, "error": "Invalid request"}

    if not data:
        return json.dumps(result), 400

    if "api_base_url" in data:
        valid, url = validate_api_url(data["api_base_url"])
        if not valid:
            result["error"] = url
            return json.dumps(result), 400
        if not set_api_base_url(url):
            result["error"] = "Failed to set API URL"
            return json.dumps(result), 500
        result["api_base_url"] = get_api_base_url()
        print(f"[SimpleChat] Config updated: api_base_url={url}")
        log_json({"type": "config", "action": "set_api_base_url", "url": url})

    if "api_key" in data:
        key = data["api_key"]
        if key and isinstance(key, str) and len(key) <= 500:
            if not set_api_key(key):
                result["error"] = "Failed to set API key"
                return json.dumps(result), 500
            print(f"[SimpleChat] Config updated: api_key={key[:10]}...")
            log_json({"type": "config", "action": "set_api_key"})
        else:
            result["error"] = "Invalid API key"
            return json.dumps(result), 400

    if "api_model" in data:
        model = data["api_model"]
        if model and isinstance(model, str) and len(model) <= 200:
            if not set_api_model(model):
                result["error"] = "Failed to set API model"
                return json.dumps(result), 500
            print(f"[SimpleChat] Config updated: api_model={model}")
            log_json({"type": "config", "action": "set_api_model", "model": model})
        else:
            result["error"] = "Invalid API model"
            return json.dumps(result), 400

    result["success"] = True
    result["api_model"] = get_api_model()
    return json.dumps(result)


@app.route("/models", methods=["GET"])
def list_models():
    url = request.args.get("url", "").strip()
    if not url:
        url = get_api_base_url()

    valid, validated_url = validate_api_url(url)
    if not valid:
        return json.dumps({"error": validated_url}), 400

    key = request.args.get("key", "").strip()
    if not key:
        key = get_api_key()

    print(f"[SimpleChat] Fetching models from {validated_url}/models")
    log_json({"type": "models", "action": "fetch", "url": validated_url})

    try:
        request_headers = (
            {"Authorization": f"Bearer {key}"} if key and key != "[NONE]" else {}
        )
        request_url = f"{validated_url}/models"
        log_json(
            {
                "type": "models",
                "action": "fetch",
                "http": {
                    "method": "GET",
                    "url": request_url,
                    "version": REQUEST_PROTOCOL,
                },
                "headers": {
                    k: v if k != "Authorization" else "[REDACTED]"
                    for k, v in request_headers.items()
                },
            }
        )

        resp = requests.get(
            request_url,
            headers=request_headers,
            timeout=10,
        )
        if resp.status_code == 200:
            data = resp.json()
            full_models = []
            model_ids = []

            items = []
            if isinstance(data, list):
                items = data
            elif "data" in data:
                items = data["data"]
            elif "models" in data:
                items = data["models"]

            for item in items:
                if isinstance(item, str):
                    model_ids.append(item)
                    full_models.append({"id": item})
                elif isinstance(item, dict) and "id" in item:
                    model_ids.append(item["id"])
                    full_models.append(item)

            print(f"[SimpleChat] Found {len(model_ids)} models: {model_ids}")
            log_json(
                {
                    "type": "models",
                    "action": "success",
                    "http": {
                        "version": http_version(resp),
                        "status_code": resp.status_code,
                        "reason": resp.reason,
                    },
                    "headers": safe_headers(resp.headers),
                    "count": len(model_ids),
                    "models": model_ids,
                    "response": data,
                }
            )
            return json.dumps({"models": model_ids, "response": {"data": full_models}})
        else:
            print(f"[SimpleChat] Failed to fetch models: HTTP {resp.status_code}")
            log_json(
                {
                    "type": "models",
                    "action": "error",
                    "http": {
                        "version": http_version(resp),
                        "status_code": resp.status_code,
                        "reason": resp.reason,
                    },
                    "headers": safe_headers(resp.headers),
                }
            )
            return json.dumps({"error": f"HTTP {resp.status_code}"}), resp.status_code
    except requests.exceptions.Timeout:
        print(f"[SimpleChat] Model fetch timeout")
        log_json({"type": "models", "action": "error", "detail": "timeout"})
        return json.dumps({"error": "Request timeout"}), 504
    except Exception as e:
        print(f"[SimpleChat] Model fetch error: {e}")
        log_json({"type": "models", "action": "error", "detail": str(e)})
        return json.dumps({"error": str(e)}), 500


if __name__ == "__main__":
    host = CONFIG["server"]["host"]
    port = CONFIG["server"]["port"]
    app.run(host=host, port=port, debug=True)
