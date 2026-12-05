import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import Mock, patch

from scandoc_agent.config import (
    DEFAULT_MODELS_CONFIG,
    MODELS_CONFIG,
    ModelRequestLimiter,
    fetch_available_models,
    max_files_per_batch,
    update_models_config,
)


class ModelRequestLimiterTests(unittest.TestCase):
    def test_enforces_requests_per_minute_and_allows_expired_requests(self):
        limiter = ModelRequestLimiter(
            {"model": {"max_rpd": 3, "rpm": 2}}
        )
        start = datetime(2026, 11, 20, 10, 0, tzinfo=timezone.utc)

        limiter.reserve("model", start)
        limiter.reserve("model", start + timedelta(seconds=10))
        with self.assertRaisesRegex(RuntimeError, "một phút"):
            limiter.reserve("model", start + timedelta(seconds=20))

        limiter.reserve("model", start + timedelta(minutes=1, seconds=1))

    def test_enforces_rolling_daily_limit(self):
        limiter = ModelRequestLimiter(
            {"model": {"max_rpd": 1, "rpm": 5}}
        )
        start = datetime(2026, 11, 20, 10, 0, tzinfo=timezone.utc)

        limiter.reserve("model", start)
        with self.assertRaisesRegex(RuntimeError, "24 giờ"):
            limiter.reserve("model", start + timedelta(hours=12))
        limiter.reserve("model", start + timedelta(days=1, seconds=1))

    def test_rejects_unconfigured_model(self):
        limiter = ModelRequestLimiter({})

        with self.assertRaisesRegex(ValueError, "không được hỗ trợ"):
            limiter.reserve("unknown")

    def test_batch_size_respects_model_rpm_and_role_count(self):
        self.assertEqual(
            max_files_per_batch("gemini-3.8-flash", role_count=4),
            1,
        )
        self.assertEqual(
            max_files_per_batch("gemini-3.5-flash-lite", role_count=4),
            3,
        )
        with self.assertRaisesRegex(ValueError, "ít nhất một role"):
            max_files_per_batch("gemini-3.5-flash-lite", role_count=0)

    def test_fetch_available_models_filters_and_populates_quota(self):
        mock_models = [
            SimpleNamespace(
                name="models/gemini-2.5-flash",
                supported_actions=["generateContent"],
            ),
            SimpleNamespace(
                name="models/gemini-2.5-pro",
                supported_actions=["generateContent"],
            ),
            SimpleNamespace(
                name="models/gemini-preview-tts",
                supported_actions=["generateContent"],
            ),
            SimpleNamespace(
                name="models/embedding-001",
                supported_actions=["embedContent"],
            ),
        ]
        mock_client = SimpleNamespace(
            models=SimpleNamespace(list=Mock(return_value=mock_models))
        )

        with patch("google.genai.Client", return_value=mock_client):
            models = fetch_available_models(api_key="mock-key")

        self.assertIn("gemini-2.5-flash", models)
        self.assertEqual(models["gemini-2.5-flash"], {"max_rpd": 200, "rpm": 15})
        self.assertIn("gemini-2.5-pro", models)
        self.assertEqual(models["gemini-2.5-pro"], {"max_rpd": 50, "rpm": 2})
        # TTS and embedding models should be excluded
        self.assertNotIn("gemini-preview-tts", models)
        self.assertNotIn("embedding-001", models)
        # Default models should still be present
        self.assertIn("gemini-3.5-flash-lite", models)

    def test_update_models_config_updates_in_place_and_handles_error(self):
        mock_models = {
            "gemini-custom": {"max_rpd": 100, "rpm": 10},
        }
        original = dict(MODELS_CONFIG)
        try:
            with patch(
                "scandoc_agent.config.fetch_available_models",
                return_value=mock_models,
            ):
                update_models_config("mock-key")
                self.assertIn("gemini-custom", MODELS_CONFIG)
                self.assertIn("gemini-3.5-flash-lite", MODELS_CONFIG)

            # On exception, MODELS_CONFIG does not crash
            with patch(
                "scandoc_agent.config.fetch_available_models",
                side_effect=RuntimeError("API error"),
            ):
                result = update_models_config("mock-key")
                self.assertIs(result, MODELS_CONFIG)
        finally:
            MODELS_CONFIG.clear()
            MODELS_CONFIG.update(original)


if __name__ == "__main__":
    unittest.main()
