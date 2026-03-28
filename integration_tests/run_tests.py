#!/usr/bin/env python3
"""
Integration tests for SimpleChat.
Tests the full application stack with a mock API server.

Usage:
    # Run all tests:
    python -m integration_tests.run_tests

    # Run with a live backend server (set API_BASE_URL env var):
    SIMPLECHAT_API_BASE_URL=http://your-server:8000/v1 python -m integration_tests.run_tests

Notes:
    - Mock server runs on port 8001
    - Flask app runs on port 5002
    - Tests can be run individually: python -m integration_tests.test_index
"""

import sys
import os
import time
import threading
import json
import requests
from http.server import HTTPServer
import subprocess
import signal

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from integration_tests.mock_server import MockAPIHandler, run_server


MOCK_SERVER_PORT = 8001
APP_PORT = 5002
BASE_URL = f"http://127.0.0.1:{APP_PORT}"
MOCK_URL = f"http://127.0.0.1:{MOCK_SERVER_PORT}"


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


_mock_server = None
_flask_process = None


def start_mock_server(**kwargs):
    """Start mock server in background thread."""
    global _mock_server

    MockAPIHandler.include_reasoning = kwargs.get("include_reasoning", False)
    MockAPIHandler.include_model = kwargs.get("include_model", True)
    MockAPIHandler.error_status = kwargs.get("error_status", None)
    MockAPIHandler.delay = kwargs.get("delay", 0.02)

    if _mock_server is not None:
        try:
            _mock_server.shutdown()
            _mock_server.server_close()
        except:
            pass

    time.sleep(0.2)

    _mock_server = HTTPServer(("127.0.0.1", MOCK_SERVER_PORT), MockAPIHandler)
    thread = threading.Thread(target=_mock_server.serve_forever, daemon=True)
    thread.start()
    time.sleep(0.3)
    return _mock_server


def start_flask_app():
    """Start Flask app in subprocess with proper config."""
    global _flask_process

    test_dir = os.path.dirname(os.path.abspath(__file__))

    env = os.environ.copy()
    env["SIMPLECHAT_CONFIG"] = os.path.join(test_dir, "test_config.toml")
    env["SIMPLECHAT_API_BASE_URL"] = f"http://127.0.0.1:{MOCK_SERVER_PORT}/v1"
    env["SIMPLECHAT_API_MODEL"] = "test-model"

    _flask_process = subprocess.Popen(
        [sys.executable, "app.py"],
        cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    time.sleep(2.0)

    if _flask_process.poll() is not None:
        stdout, stderr = _flask_process.communicate()
        print(f"Flask failed to start: {stderr.decode()}")
        return None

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
        has_url = f"127.0.0.1:{MOCK_SERVER_PORT}" in resp.text
        results.record("Index shows API URL", has_url, "missing API URL")
    except Exception as e:
        results.record("Index shows API URL", False, str(e))

    return results


def test_chat_endpoint():
    """Test chat endpoint with mock server."""
    results = TestResults()

    try:
        resp = requests.post(
            f"{BASE_URL}/chat",
            json={"messages": [{"role": "user", "content": "Hello"}]},
            stream=True,
            timeout=10,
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
            timeout=10,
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
            timeout=10,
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
        results.record("Chat returns content", passed, f"content='{full_content[:50]}'")
    except Exception as e:
        results.record("Chat returns content", False, str(e))

    return results


def test_chat_with_reasoning():
    """Test chat with reasoning content."""
    results = TestResults()

    start_mock_server(include_reasoning=True, delay=0.01)
    time.sleep(0.5)

    try:
        resp = requests.post(
            f"{BASE_URL}/chat",
            json={"messages": [{"role": "user", "content": "Think about this"}]},
            stream=True,
            timeout=10,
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

    start_mock_server(error_status=500, delay=0.01)
    time.sleep(0.5)

    try:
        resp = requests.post(
            f"{BASE_URL}/chat",
            json={"messages": [{"role": "user", "content": "test"}]},
            stream=True,
            timeout=10,
        )
        passed = resp.status_code == 500
        results.record("Chat handles 500 error", passed, f"status={resp.status_code}")
    except Exception as e:
        results.record("Chat handles 500 error", False, str(e))

    try:
        resp = requests.post(f"{BASE_URL}/chat", json={}, timeout=10)
        passed = resp.status_code == 400
        results.record(
            "Chat handles missing messages", passed, f"status={resp.status_code}"
        )
    except Exception as e:
        results.record("Chat handles missing messages", False, str(e))

    return results


def test_models_endpoint():
    """Test /v1/models proxy endpoint."""
    results = TestResults()

    try:
        resp = requests.get(f"{MOCK_URL}/v1/models", timeout=5)
        passed = resp.status_code == 200
        data = resp.json()
        passed = passed and "data" in data
        results.record("Models endpoint works", passed, f"status={resp.status_code}")
    except Exception as e:
        results.record("Models endpoint works", False, str(e))

    return results


def run_all_tests():
    """Run all integration tests."""
    print("=" * 60)
    print("SimpleChat Integration Tests")
    print("=" * 60)
    print(f"Mock server port: {MOCK_SERVER_PORT}")
    print(f"App port: {APP_PORT}")

    print("\n[1] Starting mock server...")
    start_mock_server()

    print("[2] Starting Flask app...")
    start_flask_app()

    print("\n[3] Running tests...\n")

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

    print("\n--- Models Endpoint ---")
    r = test_models_endpoint()
    all_results.passed += r.passed
    all_results.failed += r.failed
    all_results.errors.extend(r.errors)

    print("\n" + "=" * 60)
    success = all_results.summary()

    print("\n[4] Cleaning up...")
    stop_flask_app()
    if _mock_server:
        _mock_server.shutdown()

    return all_results


if __name__ == "__main__":
    try:
        success = run_all_tests()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\nTests interrupted")
        stop_flask_app()
        sys.exit(1)
