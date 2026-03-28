import os
import sys
import json
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class TestLogJson(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.log_dir = os.path.join(self.temp_dir, "logs")

    def tearDown(self):
        import shutil

        shutil.rmtree(self.temp_dir)

    def test_log_json_writes_json_format(self):
        log_file = os.path.join(self.log_dir, "chat.log")
        with patch("app.LOG_DIR", self.log_dir), patch("app.LOG_PATH", log_file):
            from app import log_json

            log_json({"key": "value"})
        with open(log_file, "r") as f:
            content = f.read()
        data = json.loads(content)
        self.assertEqual(data, {"key": "value"})

    def test_log_json_appends_entries(self):
        log_file = os.path.join(self.log_dir, "test_append.log")
        with patch("app.LOG_DIR", self.log_dir), patch("app.LOG_PATH", log_file):
            from app import log_json

            log_json({"event": "start"})
            log_json({"event": "end"})
        with open(log_file, "r") as f:
            content = f.read()
        lines = content.strip().split("\n")
        self.assertEqual(len(lines), 2)
        self.assertEqual(json.loads(lines[0]), {"event": "start"})
        self.assertEqual(json.loads(lines[1]), {"event": "end"})

    def test_log_json_creates_directory_if_not_exists(self):
        non_existent_dir = os.path.join(self.temp_dir, "new_logs")
        log_file = os.path.join(non_existent_dir, "test.log")
        self.assertFalse(os.path.exists(non_existent_dir))
        with patch("app.LOG_DIR", non_existent_dir), patch("app.LOG_PATH", log_file):
            from app import log_json

            log_json({"test": "value"})
        self.assertTrue(os.path.exists(non_existent_dir))
        with open(log_file, "r") as f:
            self.assertIn("test", f.read())

    def test_log_rotation_triggers_when_over_limit(self):
        log_dir = os.path.join(self.temp_dir, "logs")
        log_file = os.path.join(log_dir, "chat.log")
        os.makedirs(log_dir, exist_ok=True)

        with (
            patch("app.LOG_DIR", log_dir),
            patch("app.LOG_PATH", log_file),
            patch("app.LOG_MAX_SIZE_MB", 0.0001),
        ):
            from app import log_json, rotate_log_if_needed

            log_json({"type": "start", "test": "value1" * 100})
            self.assertTrue(os.path.exists(log_file))
            file_size = os.path.getsize(log_file)
            print(f"File size: {file_size} bytes")

            rotate_log_if_needed()

            rotated_files = [
                f for f in os.listdir(log_dir) if f.startswith("chat.log.")
            ]
            self.assertEqual(len(rotated_files), 1)

            with open(os.path.join(log_dir, rotated_files[0]), "r") as f:
                content = f.read()
                self.assertIn("value1", content)

    def test_log_rotation_preserves_new_file(self):
        log_dir = os.path.join(self.temp_dir, "logs")
        log_file = os.path.join(log_dir, "chat.log")
        os.makedirs(log_dir, exist_ok=True)

        with (
            patch("app.LOG_DIR", log_dir),
            patch("app.LOG_PATH", log_file),
            patch("app.LOG_MAX_SIZE_MB", 0.001),
        ):
            from app import log_json, rotate_log_if_needed

            rotate_log_if_needed()
            log_json({"type": "start", "test": "value2"})

            self.assertTrue(os.path.exists(log_file))
            with open(log_file, "r") as f:
                self.assertIn("value2", f.read())


if __name__ == "__main__":
    unittest.main()
