#!/usr/bin/env python3
"""
Mock OpenAI-compatible API server for integration testing.
Simulates various response scenarios for SimpleChat testing.
"""

import json
import time
import uuid
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
import threading
import sys


class MockAPIHandler(BaseHTTPRequestHandler):
    delay = 0.05
    response_mode = "streaming"
    include_reasoning = False
    include_model = True
    error_status = None

    def log_message(self, format, *args):
        sys.stderr.write(f"[MockServer] {format % args}\n")

    def do_GET(self):
        if self.path == "/v1/models":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            response = {
                "object": "list",
                "data": [
                    {
                        "id": "test-model",
                        "object": "model",
                        "created": 1234567890,
                        "owned_by": "test",
                    }
                ],
            }
            self.wfile.write(json.dumps(response).encode())
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        if self.error_status:
            self.send_response(self.error_status)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            error = {"error": {"message": "Test error", "type": "test_error"}}
            self.wfile.write(json.dumps(error).encode())
            MockAPIHandler.error_status = None
            return

        content_length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_length)

        try:
            request = json.loads(body.decode())
        except:
            request = {}

        if self.path == "/v1/chat/completions":
            model = request.get("model", "test-model")
            messages = request.get("messages", [])
            stream = request.get("stream", False)

            user_msg = ""
            for msg in messages:
                if msg.get("role") == "user":
                    user_msg = msg.get("content", "")
                    break

            content_chunks = (
                user_msg.split()
                if user_msg
                else ["Hello", "world", "from", "mock", "server"]
            )

            if stream:
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "keep-alive")
                self.end_headers()

                if self.include_model:
                    self.wfile.write(
                        f"data: {json.dumps({'model': model})}\n\n".encode()
                    )
                    time.sleep(self.delay)

                if self.include_reasoning:
                    reasoning_chunks = [
                        "Let me think about this",
                        "Analyzing the problem",
                        "The solution is clear",
                    ]
                    for chunk in reasoning_chunks:
                        self.wfile.write(
                            f"data: {json.dumps({'choices': [{'delta': {'role': 'assistant', 'reasoning_content': chunk}}]})}\n\n".encode()
                        )
                        time.sleep(self.delay)

                for i, chunk in enumerate(content_chunks):
                    self.wfile.write(
                        f"data: {json.dumps({'choices': [{'delta': {'role': 'assistant', 'content': chunk + ' '}}]})}\n\n".encode()
                    )
                    time.sleep(self.delay)

                self.wfile.write(b"data: [DONE]\n\n")
            else:
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                response = {
                    "id": f"chatcmpl-{uuid.uuid4().hex[:8]}",
                    "object": "chat.completion",
                    "created": int(time.time()),
                    "model": model,
                    "choices": [
                        {
                            "index": 0,
                            "message": {
                                "role": "assistant",
                                "content": " ".join(content_chunks)
                                if user_msg
                                else "Mock response",
                            },
                            "finish_reason": "stop",
                        }
                    ],
                }
                self.wfile.write(json.dumps(response).encode())
        else:
            self.send_response(404)
            self.end_headers()

    def suppress_proxy_banner(self):
        pass


def run_server(
    port=8000,
    delay=0.05,
    response_mode="streaming",
    include_reasoning=False,
    include_model=True,
):
    MockAPIHandler.delay = delay
    MockAPIHandler.response_mode = response_mode
    MockAPIHandler.include_reasoning = include_reasoning
    MockAPIHandler.include_model = include_model

    server = HTTPServer(("127.0.0.1", port), MockAPIHandler)
    print(f"[MockServer] Starting on port {port}")
    server.serve_forever()


def start_server_thread(port=8000, **kwargs):
    """Start server in background thread."""
    thread = threading.Thread(
        target=run_server, args=(port,), kwargs=kwargs, daemon=True
    )
    thread.start()
    time.sleep(0.5)
    return thread


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Mock OpenAI API server")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--delay", type=float, default=0.05)
    parser.add_argument(
        "--reasoning", action="store_true", help="Include reasoning content"
    )
    parser.add_argument(
        "--no-model", action="store_true", help="Don't include model in response"
    )
    parser.add_argument("--error", type=int, help="Return error status code")
    args = parser.parse_args()

    MockAPIHandler.include_reasoning = args.reasoning
    MockAPIHandler.include_model = not args.no_model
    MockAPIHandler.error_status = args.error

    run_server(args.port, args.delay)
