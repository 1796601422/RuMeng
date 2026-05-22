import json
import tempfile
import unittest
from pathlib import Path

from channels.qq_channel import (
    extract_plain_text,
    is_allowed_openid,
    load_qq_config,
    save_allowed_openid,
    split_message,
)


class FakeMessage:
    content = " hello "


class QQChannelTests(unittest.TestCase):
    def test_load_official_config(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = Path(temp_dir) / "qq_config.json"
            config_path.write_text(
                json.dumps(
                    {
                        "app_id": "1904049896",
                        "app_secret": "secret",
                        "allowed_user_ids": ["1796601422"],
                        "allowed_user_openids": ["openid-1"],
                        "bootstrap_first_user": False,
                    }
                ),
                encoding="utf-8",
            )

            config = load_qq_config(config_path)

            self.assertEqual(config.app_id, "1904049896")
            self.assertIn("openid-1", config.allowed_user_openids)
            self.assertFalse(config.bootstrap_first_user)

    def test_requires_app_id_and_secret(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = Path(temp_dir) / "qq_config.json"
            config_path.write_text("{}", encoding="utf-8")

            with self.assertRaises(ValueError):
                load_qq_config(config_path)

    def test_openid_allow_and_bootstrap(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = Path(temp_dir) / "qq_config.json"
            config_path.write_text(
                json.dumps(
                    {
                        "app_id": "1904049896",
                        "app_secret": "secret",
                        "allowed_user_openids": [],
                        "bootstrap_first_user": True,
                    }
                ),
                encoding="utf-8",
            )
            config = load_qq_config(config_path)

            self.assertTrue(is_allowed_openid("openid-1", config))
            save_allowed_openid("openid-1", config_path)
            rebound = load_qq_config(config_path)
            self.assertIn("openid-1", rebound.allowed_user_openids)
            self.assertFalse(rebound.bootstrap_first_user)
            self.assertFalse(is_allowed_openid("openid-2", rebound))

    def test_extracts_text_and_splits_long_messages(self):
        self.assertEqual(extract_plain_text(FakeMessage()), "hello")
        self.assertEqual(split_message("abcdef", max_chars=2), ["ab", "cd", "ef"])


if __name__ == "__main__":
    unittest.main()
