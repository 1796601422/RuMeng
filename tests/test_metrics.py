import tempfile
import unittest
from pathlib import Path

from metrics import MetricsStore


class MetricsStoreTests(unittest.TestCase):
    def test_records_usage_and_cache_fields(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = MetricsStore(Path(temp_dir) / "metrics.db")

            store.record(
                turn_id=3,
                purpose="chat",
                model="test-model",
                usage={
                    "prompt_tokens": 100,
                    "completion_tokens": 20,
                    "total_tokens": 120,
                    "prompt_cache_hit_tokens": 60,
                    "prompt_cache_miss_tokens": 40,
                },
                latency_ms=123,
            )

            recent = store.recent()
            summary = store.summary()

            self.assertEqual(len(recent), 1)
            self.assertEqual(recent[0].turn_id, 3)
            self.assertEqual(recent[0].cache_hit_tokens, 60)
            self.assertEqual(summary["total_tokens"], 120)
            self.assertEqual(summary["cache_hit_rate"], 0.6)

    def test_parses_nested_cached_tokens(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = MetricsStore(Path(temp_dir) / "metrics.db")

            parsed = store.parse_usage(
                {
                    "input_tokens": 80,
                    "output_tokens": 10,
                    "prompt_tokens_details": {"cached_tokens": 50},
                }
            )

            self.assertEqual(parsed["prompt_tokens"], 80)
            self.assertEqual(parsed["completion_tokens"], 10)
            self.assertEqual(parsed["cache_hit_tokens"], 50)


if __name__ == "__main__":
    unittest.main()
