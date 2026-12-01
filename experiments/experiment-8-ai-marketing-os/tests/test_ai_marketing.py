import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from ai_marketing import generate_marketing_plans, load_ark_config  # noqa: E402


class ArkMarketingTest(unittest.TestCase):
    def test_ark_config_requires_key_and_model(self):
        config = load_ark_config({"ARK_API_KEY": "secret", "ARK_MODEL": "ep-test", "ARK_BASE_URL": "https://ark.example/v3/"})
        self.assertTrue(config["configured"])
        self.assertEqual(config["base_url"], "https://ark.example/v3")
        self.assertFalse(load_ark_config({"ARK_API_KEY": "secret"})["configured"])

    def test_request_uses_server_key_and_excludes_raw_reviews(self):
        plan = {"name": "test", "insight": "aggregate-only"}
        response_body = json.dumps({"choices": [{"message": {"content": json.dumps({"plans": [plan]})}}]}).encode()

        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def read(self):
                return response_body

        result = {
            "brand": {"brand_name": "Demo"},
            "consumer": {"sample_size": 40, "topic_ranking": [{"topic": "price", "count": 10, "evidence_refs": ["PRIVATE-REVIEW-ID"]}]},
            "content_opportunities": {"top_opportunity": {"topic": "price", "evidence_refs": ["PRIVATE-REVIEW-ID"]}},
            "review": "RAW-REVIEW-SHOULD-NOT-SEND",
        }
        config = {"api_key": "server-only-secret", "base_url": "https://ark.example/api/v3", "model": "ep-test"}
        with patch("ai_marketing.urlopen", return_value=Response()) as mocked:
            plans = generate_marketing_plans(result, config, count=2)

        request = mocked.call_args.args[0]
        request_body = request.data.decode("utf-8")
        self.assertEqual(request.full_url, "https://ark.example/api/v3/chat/completions")
        self.assertEqual(request.get_header("Authorization"), "Bearer server-only-secret")
        self.assertNotIn("server-only-secret", request_body)
        self.assertNotIn("RAW-REVIEW-SHOULD-NOT-SEND", request_body)
        self.assertNotIn("PRIVATE-REVIEW-ID", request_body)
        self.assertEqual(plans, [plan])


if __name__ == "__main__":
    unittest.main()
