import os
import sys
import json
import unittest
from unittest.mock import patch, MagicMock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def setUpModule():
    os.environ["SIMPLECHAT_CONFIG"] = ""
    for key in list(os.environ.keys()):
        if key.startswith("SIMPLECHAT_") and key != "SIMPLECHAT_CONFIG":
            del os.environ[key]


class TestIndexRoute(unittest.TestCase):
    def setUp(self):
        from app import app

        app.config["TESTING"] = True
        self.client = app.test_client()

    def test_index_returns_template(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)

    def test_index_contains_api_base(self):
        response = self.client.get("/")
        self.assertIn(b"http://localhost:8000/v1", response.data)

    def test_index_contains_api_model(self):
        response = self.client.get("/")
        self.assertIn(b"MiniMaxAI/MiniMax-M2.5", response.data)


class TestChatRoute(unittest.TestCase):
    def setUp(self):
        from app import app

        app.config["TESTING"] = True
        self.client = app.test_client()

    def test_chat_requires_json(self):
        response = self.client.post("/chat")
        self.assertEqual(response.status_code, 415)

    def test_chat_accepts_json(self):
        response = self.client.post(
            "/chat", json={"messages": [{"role": "user", "content": "hello"}]}
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/event-stream", response.content_type)

    def test_chat_has_correct_headers(self):
        response = self.client.post(
            "/chat", json={"messages": [{"role": "user", "content": "hello"}]}
        )
        self.assertEqual(response.headers.get("Cache-Control"), "no-cache")
        self.assertEqual(response.headers.get("Connection"), "keep-alive")


class TestChatRouteWithMock(unittest.TestCase):
    def setUp(self):
        from app import app

        app.config["TESTING"] = True
        self.client = app.test_client()

    @patch("app.requests.post")
    def test_chat_successful_stream(self, mock_post):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.raise_for_status = MagicMock()
        mock_response.iter_lines = MagicMock(
            return_value=iter(
                [b'data: {"choices":[{"delta":{"content":"Hello"}}]', b"data: [DONE]"]
            )
        )
        mock_post.return_value = mock_response

        response = self.client.post(
            "/chat", json={"messages": [{"role": "user", "content": "test"}]}
        )

        self.assertEqual(response.status_code, 200)
        data = response.data.decode("utf-8")
        self.assertIn("data:", data)

    @patch("app.requests.post")
    def test_chat_stream_returns_complete_content(self, mock_post):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.raise_for_status = MagicMock()
        mock_response.iter_lines = MagicMock(
            return_value=iter(
                [
                    b'data: {"choices":[{"delta":{"content":"Hello"}}]',
                    b'data: {"choices":[{"delta":{"content":" World"}}]',
                    b"data: [DONE]",
                ]
            )
        )
        mock_post.return_value = mock_response

        response = self.client.post(
            "/chat", json={"messages": [{"role": "user", "content": "test"}]}
        )

        self.assertEqual(response.status_code, 200)
        data = response.data.decode("utf-8")
        self.assertIn('"content":"Hello"', data)
        self.assertIn('"content":" World"', data)
        self.assertIn("data: [DONE]", data)

    @patch("app.requests.post")
    def test_chat_stream_with_reasoning_content(self, mock_post):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.raise_for_status = MagicMock()
        mock_response.iter_lines = MagicMock(
            return_value=iter(
                [
                    b'data: {"choices":[{"delta":{"reasoning_content":"Let me think about bubblesort."}}]',
                    b'data: {"choices":[{"delta":{"content":"BubbleSort works by"}}]',
                    b"data: [DONE]",
                ]
            )
        )
        mock_post.return_value = mock_response

        response = self.client.post(
            "/chat",
            json={"messages": [{"role": "user", "content": "implement bubblesort"}]},
        )

        self.assertEqual(response.status_code, 200)
        data = response.data.decode("utf-8")
        self.assertIn('"reasoning_content":"Let me think about bubblesort."', data)
        self.assertIn('"content":"BubbleSort works by"', data)

    @patch("app.requests.post")
    def test_chat_stream_yields_each_chunk_separately(self, mock_post):
        chunks_received = []

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.raise_for_status = MagicMock()

        def mock_iter_lines():
            for chunk in [
                b'data: {"chunk":1}',
                b'data: {"chunk":2}',
                b'data: {"chunk":3}',
                b"data: [DONE]",
            ]:
                yield chunk

        mock_response.iter_lines = mock_iter_lines
        mock_post.return_value = mock_response

        response = self.client.post(
            "/chat", json={"messages": [{"role": "user", "content": "test"}]}
        )

        data = response.data.decode("utf-8")
        lines = [line for line in data.split("\n") if line]

        self.assertGreaterEqual(len(lines), 3)
        self.assertIn('data: {"chunk":1}', lines[0])
        self.assertIn('data: {"chunk":2}', lines[1])
        self.assertIn('data: {"chunk":3}', lines[2])

    @patch("app.requests.post")
    def test_chat_stream_preserves_line_format(self, mock_post):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.raise_for_status = MagicMock()
        mock_response.iter_lines = MagicMock(
            return_value=iter(
                [
                    b'data: {"choices":[{"delta":{"content":"First chunk"}}]',
                    b'data: {"choices":[{"delta":{"content":"Second chunk"}}]',
                    b"data: [DONE]",
                ]
            )
        )
        mock_post.return_value = mock_response

        response = self.client.post(
            "/chat", json={"messages": [{"role": "user", "content": "test"}]}
        )

        data = response.data.decode("utf-8")
        lines = [l for l in data.split("\n") if l]

        self.assertTrue(lines[0].startswith("data: "))
        self.assertTrue(lines[1].startswith("data: "))
        self.assertTrue(lines[2].startswith("data: "))

    @patch("app.requests.post")
    def test_chat_stream_bubblesort_question(self, mock_post):
        bubblesort_response = [
            b'data: {"choices":[{"delta":{"reasoning_content":"Let me implement bubble sort in Python. The algorithm works by"}}]',
            b'data: {"choices":[{"delta":{"reasoning_content":" repeatedly stepping through the list,"}}]',
            b'data: {"choices":[{"delta":{"reasoning_content":" comparing adjacent elements and swapping them if they are in the wrong order."}}]',
            b'data: {"choices":[{"delta":{"content":"```python\\ndef bubble_sort(arr):\\n    n = len(arr)\\n    for i in range(n):\\n        for j in range(0, n-i-1):\\n            if arr[j] > arr[j+1]:\\n                arr[j], arr[j+1] = arr[j+1], arr[j]\\n    return arr\\n```"}}]',
            b"data: [DONE]",
        ]

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.raise_for_status = MagicMock()
        mock_response.iter_lines = MagicMock(return_value=iter(bubblesort_response))
        mock_post.return_value = mock_response

        response = self.client.post(
            "/chat",
            json={
                "messages": [
                    {"role": "user", "content": "implement bubblesort in python"}
                ]
            },
        )

        self.assertEqual(response.status_code, 200)
        data = response.data.decode("utf-8")

        self.assertIn("reasoning_content", data)
        self.assertIn("bubble_sort", data)
        self.assertIn("arr[j] > arr[j+1]", data)
        self.assertIn("data: [DONE]", data)

    @patch("app.requests.post")
    def test_chat_stream_integration_with_multiline_content(self, mock_post):
        multiline_code = [
            b'data: {"choices":[{"delta":{"content":"Here is the implementation:\\n```python\\n"}}]',
            b'data: {"choices":[{"delta":{"content":"def bubblesort(arr):\\n"}}]',
            b'data: {"choices":[{"delta":{"content":"    n = len(arr)\\n"}}]',
            b'data: {"choices":[{"delta":{"content":"    for i in range(n):\\n"}}]',
            b'data: {"choices":[{"delta":{"content":"        for j in range(0, n-i-1):\\n"}}]',
            b'data: {"choices":[{"delta":{"content":"            if arr[j] > arr[j+1]:\\n"}}]',
            b'data: {"choices":[{"delta":{"content":"                arr[j], arr[j+1] = arr[j+1], arr[j]\\n"}}]',
            b'data: {"choices":[{"delta":{"content":"    return arr\\n```\\n"}}]',
            b"data: [DONE]",
        ]

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.raise_for_status = MagicMock()
        mock_response.iter_lines = MagicMock(return_value=iter(multiline_code))
        mock_post.return_value = mock_response

        response = self.client.post(
            "/chat",
            json={"messages": [{"role": "user", "content": "show me bubblesort code"}]},
        )

        self.assertEqual(response.status_code, 200)
        data = response.data.decode("utf-8")

        all_lines = data.split("\n")
        data_lines = [l for l in all_lines if l.startswith("data: ")]

        self.assertEqual(len(data_lines), len(multiline_code))

        self.assertIn("def bubblesort", data)
        self.assertIn("arr[j] > arr[j+1]", data)
        self.assertIn("return arr", data)

    @patch("app.requests.post")
    def test_chat_stream_sequential_chunks_preserved(self, mock_post):
        """Test that each chunk is yielded sequentially and not combined."""
        chunk_data = [
            b'data: {"chunk": 1, "content": "Hello"}',
            b'data: {"chunk": 2, "content": "World"}',
            b'data: {"chunk": 3, "content": "Test"}',
            b"data: [DONE]",
        ]

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.raise_for_status = MagicMock()

        call_count = [0]

        def mock_iter_lines():
            for i, chunk in enumerate(chunk_data):
                call_count[0] += 1
                yield chunk

        mock_response.iter_lines = mock_iter_lines
        mock_post.return_value = mock_response

        response = self.client.post(
            "/chat", json={"messages": [{"role": "user", "content": "test"}]}
        )

        data = response.data.decode("utf-8")
        lines = [l for l in data.split("\n") if l]

        self.assertEqual(
            len(lines), 4, f"Expected 4 lines but got {len(lines)}: {lines}"
        )
        self.assertIn('"chunk": 1', lines[0])
        self.assertIn('"chunk": 2', lines[1])
        self.assertIn('"chunk": 3', lines[2])
        self.assertIn("[DONE]", lines[3])

        self.assertEqual(call_count[0], 4, "iter_lines should have been called 4 times")

    @patch("app.requests.post")
    def test_chat_stream_with_json_parse_error_handling(self, mock_post):
        """Test that invalid JSON in streaming response is handled gracefully."""
        chunks_with_invalid = [
            b'data: {"valid": true}',
            b"data: this is not valid json",
            b'data: {"also": "valid"}',
            b"data: [DONE]",
        ]

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.raise_for_status = MagicMock()
        mock_response.iter_lines = MagicMock(return_value=iter(chunks_with_invalid))
        mock_post.return_value = mock_response

        response = self.client.post(
            "/chat", json={"messages": [{"role": "user", "content": "test"}]}
        )

        self.assertEqual(response.status_code, 200)
        data = response.data.decode("utf-8")

        lines = [l for l in data.split("\n") if l]
        self.assertEqual(len(lines), 4)

        self.assertIn('"valid": true', lines[0])
        self.assertIn("this is not valid json", lines[1])
        self.assertIn('"also": "valid"', lines[2])

    @patch("app.requests.post")
    def test_chat_http_error_handling(self, mock_post):
        import requests

        mock_response = MagicMock()
        mock_response.status_code = 400
        mock_response.text = "Bad Request"
        mock_response.raise_for_status = MagicMock(
            side_effect=requests.exceptions.HTTPError(
                "400 Bad Request", response=mock_response
            )
        )
        mock_post.return_value = mock_response

        response = self.client.post(
            "/chat", json={"messages": [{"role": "user", "content": "test"}]}
        )

        self.assertEqual(response.status_code, 200)
        data = response.data.decode("utf-8")
        self.assertIn("error", data)
        self.assertIn("HTTP 400", data)

    @patch("app.requests.post")
    def test_chat_http_error_no_response(self, mock_post):
        import requests

        mock_post.side_effect = requests.exceptions.HTTPError("500 Server Error")

        response = self.client.post(
            "/chat", json={"messages": [{"role": "user", "content": "test"}]}
        )

        self.assertEqual(response.status_code, 200)
        data = response.data.decode("utf-8")
        self.assertIn("error", data)
        self.assertIn("HTTP", data)

    @patch("app.requests.post")
    def test_chat_empty_body_request(self, mock_post):
        response = self.client.post("/chat", data="", content_type="application/json")

        self.assertEqual(response.status_code, 400)

    @patch("app.requests.post")
    def test_chat_empty_messages_returns_error(self, mock_post):
        response = self.client.post("/chat", json={"messages": []})

        self.assertEqual(response.status_code, 200)
        data = response.data.decode("utf-8")
        self.assertIn("error", data)
        self.assertIn("No messages", data)
        mock_post.assert_not_called()

    @patch("app.requests.post")
    def test_chat_no_messages_key_returns_error(self, mock_post):
        response = self.client.post("/chat", json={})

        self.assertEqual(response.status_code, 200)
        data = response.data.decode("utf-8")
        self.assertIn("error", data)
        self.assertIn("No messages", data)
        mock_post.assert_not_called()

    @patch("app.requests.post")
    def test_chat_connection_error(self, mock_post):
        import requests

        mock_post.side_effect = requests.exceptions.ConnectionError("Failed")

        response = self.client.post(
            "/chat", json={"messages": [{"role": "user", "content": "test"}]}
        )

        self.assertEqual(response.status_code, 200)
        data = response.data.decode("utf-8")
        self.assertIn("error", data)
        self.assertIn("Connection failed", data)

    @patch("app.requests.post")
    def test_chat_timeout_error(self, mock_post):
        import requests

        mock_post.side_effect = requests.exceptions.Timeout("Timed out")

        response = self.client.post(
            "/chat", json={"messages": [{"role": "user", "content": "test"}]}
        )

        self.assertEqual(response.status_code, 200)
        data = response.data.decode("utf-8")
        self.assertIn("error", data)
        self.assertIn("Timeout", data)


class TestEnvironmentVariables(unittest.TestCase):
    def test_default_config_loaded(self):
        from config import CONFIG

        self.assertEqual(
            CONFIG["simplechat"]["api_base_url"], "http://localhost:8000/v1"
        )
        self.assertEqual(CONFIG["simplechat"]["api_model"], "MiniMaxAI/MiniMax-M2.5")


if __name__ == "__main__":
    unittest.main()
