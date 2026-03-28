#!/usr/bin/env python3
"""
Integration tests for SimpleChat.
Tests the full application stack with the existing API server.

Usage:
    python -m integration_tests.test_integration

The tests use the API server configured in config.toml or environment variables.
"""

import sys
import os
import time
import json
import subprocess
import signal
import requests

APP_PORT = 5000
BASE_URL = f"http://127.0.0.1:{APP_PORT}"

API_SERVER = os.environ.get(
    "SIMPLECHAT_API_BASE_URL", "http://localhost:8000/v1"
).replace("/v1", "")
API_MODEL = os.environ.get("SIMPLECHAT_API_MODEL", "MiniMaxAI/MiniMax-M2.5")


class TestResults:
    def __init__(self):
        self.passed = 0
        self.failed = 0
        self.errors = []

    def record(self, name, passed, error=None):
        if passed:
            self.passed += 1
            print(f"  ✓ {name}")
        else:
            self.failed += 1
            self.errors.append((name, error))
            print(f"  ✗ {name}: {error}")

    def summary(self):
        total = self.passed + self.failed
        print(f"\nResults: {self.passed}/{total} passed")
        if self.failed:
            print("Failures:")
            for name, error in self.errors:
                print(f"  - {name}: {error}")
        return self.failed == 0


_flask_process = None


def start_flask_app():
    """Start Flask app as subprocess."""
    global _flask_process

    project_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    env = os.environ.copy()
    env["SIMPLECHAT_API_BASE_URL"] = f"{API_SERVER}/v1"
    env["SIMPLECHAT_API_MODEL"] = API_MODEL

    _flask_process = subprocess.Popen(
        [sys.executable, "app.py"],
        cwd=project_dir,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    time.sleep(2.0)

    if _flask_process.poll() is not None:
        stdout, stderr = _flask_process.communicate()
        print(f"Flask failed to start: {stderr.decode()}")
        return None

    print(f"[Test] Flask started on port {APP_PORT}")
    return _flask_process


def stop_flask_app():
    """Stop Flask app."""
    global _flask_process
    if _flask_process:
        _flask_process.terminate()
        try:
            _flask_process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            _flask_process.kill()


def test_index_route():
    """Test that index route returns HTML."""
    results = TestResults()

    try:
        resp = requests.get(BASE_URL, timeout=5)
        passed = resp.status_code == 200 and "text/html" in resp.headers.get(
            "Content-Type", ""
        )
        results.record("Index returns HTML", passed, f"status={resp.status_code}")
    except Exception as e:
        results.record("Index returns HTML", False, str(e))

    try:
        resp = requests.get(BASE_URL, timeout=5)
        passed = "SimpleChat" in resp.text
        results.record("Index contains SimpleChat", passed, "missing text")
    except Exception as e:
        results.record("Index contains SimpleChat", False, str(e))

    try:
        resp = requests.get(BASE_URL, timeout=5)
        has_url = API_SERVER.replace("http://", "") in resp.text
        results.record("Index shows API URL", has_url, f"missing {API_SERVER}")
    except Exception as e:
        results.record("Index shows API URL", False, str(e))

    return results


def test_chat_endpoint():
    """Test chat endpoint with streaming."""
    results = TestResults()

    try:
        resp = requests.post(
            f"{BASE_URL}/chat",
            json={"messages": [{"role": "user", "content": "Hello"}]},
            stream=True,
            timeout=30,
        )
        passed = resp.status_code == 200
        results.record(
            "Chat endpoint returns 200", passed, f"status={resp.status_code}"
        )
    except Exception as e:
        results.record("Chat endpoint returns 200", False, str(e))

    try:
        resp = requests.post(
            f"{BASE_URL}/chat",
            json={"messages": [{"role": "user", "content": "Hello"}]},
            stream=True,
            timeout=30,
        )
        chunks = []
        for line in resp.iter_lines():
            if line:
                line = line.decode("utf-8")
                if line.startswith("data: "):
                    data = line[6:]
                    if data != "[DONE]":
                        chunks.append(data)
        passed = len(chunks) > 0
        results.record("Chat returns streaming data", passed, f"chunks={len(chunks)}")
    except Exception as e:
        results.record("Chat returns streaming data", False, str(e))

    try:
        resp = requests.post(
            f"{BASE_URL}/chat",
            json={"messages": [{"role": "user", "content": "test message"}]},
            stream=True,
            timeout=30,
        )
        full_content = ""
        for line in resp.iter_lines():
            if line:
                line = line.decode("utf-8")
                if line.startswith("data: "):
                    data = line[6:]
                    if data != "[DONE]":
                        try:
                            json_data = json.loads(data)
                            if json_data.get("choices"):
                                content = (
                                    json_data["choices"][0]
                                    .get("delta", {})
                                    .get("content", "")
                                )
                                full_content += content
                        except:
                            pass
        passed = len(full_content) > 0
        results.record(
            "Chat returns content", passed, f"content='{full_content[:50]}...'"
        )
    except Exception as e:
        results.record("Chat returns content", False, str(e))

    return results


def test_chat_with_reasoning():
    """Test chat with reasoning content (if supported)."""
    results = TestResults()

    try:
        resp = requests.post(
            f"{BASE_URL}/chat",
            json={
                "messages": [
                    {"role": "user", "content": "Think about this problem carefully"}
                ]
            },
            stream=True,
            timeout=30,
        )
        has_reasoning = False
        for line in resp.iter_lines():
            if line:
                line = line.decode("utf-8")
                if line.startswith("data: "):
                    data = line[6:]
                    if data != "[DONE]":
                        try:
                            json_data = json.loads(data)
                            if json_data.get("choices"):
                                reasoning = (
                                    json_data["choices"][0]
                                    .get("delta", {})
                                    .get("reasoning_content", "")
                                )
                                if reasoning:
                                    has_reasoning = True
                                    break
                        except:
                            pass
        results.record("Chat includes reasoning", has_reasoning, "no reasoning found")
    except Exception as e:
        results.record("Chat includes reasoning", False, str(e))

    return results


def test_error_handling():
    """Test error handling."""
    results = TestResults()

    try:
        resp = requests.post(f"{BASE_URL}/chat", json={}, timeout=10)
        has_error = False
        for line in resp.iter_lines():
            if line:
                line = line.decode("utf-8")
                if line.startswith("data: ") and "error" in line:
                    has_error = True
                    break
        results.record(
            "Chat handles missing messages", has_error, "no error in response"
        )
    except Exception as e:
        results.record("Chat handles missing messages", False, str(e))

    return results


def test_models_endpoint():
    """Test /v1/models proxy endpoint."""
    results = TestResults()

    try:
        resp = requests.get(f"{API_SERVER}/v1/models", timeout=10)
        passed = resp.status_code == 200
        data = resp.json()
        passed = passed and "data" in data
        results.record(
            "API server models endpoint works", passed, f"status={resp.status_code}"
        )
    except Exception as e:
        results.record("API server models endpoint works", False, str(e))

    return results


def test_frontend_renders_linebreaks():
    """Test that frontend JavaScript properly renders line breaks."""
    results = TestResults()

    try:
        js_test = """
        const document = {
            createElement: function(tag) {
                return {
                    _text: '',
                    get textContent() { return this._text; },
                    set textContent(v) { 
                        this._text = v;
                        this._innerHTML = v.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
                    },
                    get innerHTML() { return this._innerHTML; },
                    set innerHTML(v) { this._innerHTML = v; }
                };
            }
        };

        const escapeFirst = (text) => {
            const div = document.createElement('div');
            div.textContent = text;
            return div.innerHTML;
        };

        const processContent = (text) => {
            if (!text) return '';
            const escaped = escapeFirst(text);
            const parts = escaped.split(/(```)/g);
            let result = '';
            let inCode = false;
            for (const p of parts) {
                if (p === '```') {
                    inCode = !inCode;
                    continue;
                }
                if (inCode) {
                    result += '<pre><code>' + p + '</code></pre>';
                } else {
                    result += p.replace(/`([^`]+)`/g, '<code>$1</code>');
                }
            }
            return result;
        };

        var testInput = "line1\\nline2\\nline3";
        var output = processContent(testInput);
        console.log("OUTPUT:" + output);
        var hasNL = output.indexOf("\\n") >= 0;
        console.log("HAS_NL:" + hasNL);
        """

        proc = subprocess.run(
            ["node", "-e", js_test], capture_output=True, text=True, timeout=10
        )

        output = proc.stdout + proc.stderr

        has_newlines = "HAS_NL:true" in output
        results.record(
            "Frontend preserves newlines", has_newlines, f"output: {output[:300]}"
        )

    except Exception as e:
        results.record("Frontend preserves newlines", False, str(e))

    return results


def run_all_tests():
    """Run all integration tests."""
    print("=" * 60)
    print("SimpleChat Integration Tests")
    print("=" * 60)
    print(f"API server: {API_SERVER}")
    print(f"Model: {API_MODEL}")
    print(f"App: {BASE_URL}")
    print("-" * 60)

    print("\n[1] Starting Flask app...")
    start_flask_app()

    print("\n[2] Running tests...\n")

    all_results = TestResults()

    print("--- Index Route ---")
    r = test_index_route()
    all_results.passed += r.passed
    all_results.failed += r.failed
    all_results.errors.extend(r.errors)

    print("\n--- Chat Endpoint ---")
    r = test_chat_endpoint()
    all_results.passed += r.passed
    all_results.failed += r.failed
    all_results.errors.extend(r.errors)

    print("\n--- Reasoning Content ---")
    r = test_chat_with_reasoning()
    all_results.passed += r.passed
    all_results.failed += r.failed
    all_results.errors.extend(r.errors)

    print("\n--- Error Handling ---")
    r = test_error_handling()
    all_results.passed += r.passed
    all_results.failed += r.failed
    all_results.errors.extend(r.errors)

    print("\n--- API Server ---")
    r = test_models_endpoint()
    all_results.passed += r.passed
    all_results.failed += r.failed
    all_results.errors.extend(r.errors)

    print("\n--- Frontend Rendering ---")
    r = test_frontend_renders_linebreaks()
    all_results.passed += r.passed
    all_results.failed += r.failed
    all_results.errors.extend(r.errors)

    print("\n" + "=" * 60)
    success = all_results.summary()

    print("\n[3] Cleaning up...")
    stop_flask_app()

    return all_results


if __name__ == "__main__":
    try:
        success = run_all_tests()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\nTests interrupted")
        stop_flask_app()
        sys.exit(1)
