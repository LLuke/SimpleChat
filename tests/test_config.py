import os
import sys
import tempfile
import unittest


class TestConfig(unittest.TestCase):
    def setUp(self):
        if "config" in sys.modules:
            del sys.modules["config"]
        for key in list(os.environ.keys()):
            if key.startswith("SIMPLECHAT_") or key.startswith("CONFIG_"):
                del os.environ[key]

    def test_default_config_values(self):
        from config import DEFAULT_CONFIG

        self.assertEqual(
            DEFAULT_CONFIG["simplechat"]["api_base_url"], "http://localhost:8000/v1"
        )
        self.assertEqual(
            DEFAULT_CONFIG["simplechat"]["api_model"], "MiniMaxAI/MiniMax-M2.5"
        )
        self.assertEqual(DEFAULT_CONFIG["logging"]["log_dir"], "logs")
        self.assertEqual(DEFAULT_CONFIG["logging"]["log_file"], "chat.log")

    def test_environ_override_defaults_to_true(self):
        from config import DEFAULT_CONFIG

        self.assertTrue(DEFAULT_CONFIG["config"]["environ_override"])

    def test_load_config_with_defaults(self):
        from config import load_config

        config = load_config(config_path="nonexistent.toml")
        self.assertEqual(
            config["simplechat"]["api_base_url"], "http://localhost:8000/v1"
        )
        self.assertEqual(config["logging"]["log_dir"], "logs")

    def test_env_overrides_config_when_allowed(self):
        os.environ["SIMPLECHAT_API_BASE_URL"] = "http://custom:9999/v1"
        if "config" in sys.modules:
            del sys.modules["config"]
        from config import load_config

        config = load_config(config_path="nonexistent.toml")
        self.assertEqual(config["simplechat"]["api_base_url"], "http://custom:9999/v1")

    def test_env_override_blocked_when_disabled(self):
        os.environ["SIMPLECHAT_API_BASE_URL"] = "http://custom:9999/v1"
        if "config" in sys.modules:
            del sys.modules["config"]
        with tempfile.NamedTemporaryFile(mode="w", suffix=".toml", delete=False) as f:
            f.write("[config]\nenviron_override = false\n")
            toml_path = f.name
        try:
            from config import load_config

            config = load_config(config_path=toml_path)
            self.assertEqual(
                config["simplechat"]["api_base_url"], "http://localhost:8000/v1"
            )
        finally:
            os.unlink(toml_path)

    def test_toml_file_loaded(self):
        from config import load_config

        config = load_config(config_path="config.toml")
        self.assertEqual(config["simplechat"]["api_model"], "MiniMaxAI/MiniMax-M2.5")
        self.assertEqual(config["logging"]["log_dir"], "logs")


if __name__ == "__main__":
    unittest.main()
