import os
import json
import requests
from flask import Flask, render_template, request, Response, stream_with_context

app = Flask(__name__)

API_BASE_URL = os.environ.get("API_BASE_URL", "http://localhost:8000/v1")
API_MODEL = os.environ.get("API_MODEL", "MiniMaxAI/MiniMax-M2.5")
API_KEY = os.environ.get("API_KEY", "[NONE]")

LOG_FILE = os.environ.get("LOG_FILE", "chat.log")

print(f"[CodeChat] API_BASE_URL: {API_BASE_URL}")
print(f"[CodeChat] API_MODEL: {API_MODEL}")
print(
    f"[CodeChat] API_KEY: {API_KEY[:10]}..."
    if len(API_KEY) > 10
    else f"[CodeChat] API_KEY: {API_KEY}"
)
print(f"[CodeChat] Logging to: {LOG_FILE}")


def log_json(data):
    with open(LOG_FILE, "a") as f:
        f.write(json.dumps(data) + "\n")


@app.route("/")
def index():
    return render_template("index.html", api_base=API_BASE_URL, api_model=API_MODEL)


@app.route("/chat", methods=["POST"])
def chat():
    data = request.json
    messages = data.get("messages", [])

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
            print(f"[CodeChat] Sending request to {API_BASE_URL}/chat/completions")
            print(
                f"[CodeChat] Payload: model={API_MODEL}, messages_count={len(messages)}"
            )
            resp = requests.post(
                f"{API_BASE_URL}/chat/completions",
                headers=headers,
                json=payload,
                stream=True,
                timeout=120,
            )
            print(f"[CodeChat] Response status: {resp.status_code}")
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
                        yield line + "\n"
            log_json({"type": "complete", "total_chunks": chunk_count})
            print(f"[CodeChat] Stream complete, total chunks: {chunk_count}")
        except requests.exceptions.ConnectionError as e:
            print(f"[CodeChat] ERROR: Connection failed - {e}")
            print(f"[CodeChat] ERROR: Could not connect to {API_BASE_URL}")
            log_json({"type": "error", "error": "Connection failed", "detail": str(e)})
            yield f'data: {{"error": "Connection failed: {API_BASE_URL} - {str(e)}"}}\n\n'
        except requests.exceptions.Timeout as e:
            print(f"[CodeChat] ERROR: Timeout - {e}")
            log_json({"type": "error", "error": "Timeout", "detail": str(e)})
            yield f'data: {{"error": "Timeout: {str(e)}"}}\n\n'
        except requests.exceptions.HTTPError as e:
            print(f"[CodeChat] HTTP Error: {e}")
            print(f"[CodeChat] Response: {e.response.text if e.response else 'None'}")
            log_json(
                {
                    "type": "error",
                    "error": "HTTP",
                    "status": e.response.status_code if e.response else None,
                    "detail": str(e),
                }
            )
            yield f'data: {{"error": "HTTP {e.response.status_code}: {str(e)}"}}\n\n'
        except Exception as e:
            print(f"[CodeChat] ERROR: {type(e).__name__}: {e}")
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
    app.run(host="0.0.0.0", port=5000, debug=True)
