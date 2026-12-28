import unittest
from datetime import datetime, timezone
from unittest.mock import patch
import collect


class CollectorTests(unittest.TestCase):
    def test_retain_source_timestamp_only_on_failure(self):
        old = {"sample": {"ok": True, "at": "2026-01-01", "value": [2]}}
        now = datetime(2026, 1, 2, tzinfo=timezone.utc)
        with patch("builtins.print"):
            data = collect.collect({"sample": lambda: 1 / 0, "new": lambda: [7]}, old, now)
        self.assertEqual(data["sample"], {"ok": False, "at": "2026-01-01", "value": [2]})
        self.assertEqual(data["new"]["at"], now.isoformat())

    def test_timeout_retry_is_bounded(self):
        with patch("collect.us", side_effect=[collect.URLError(TimeoutError()), 1]) as get:
            self.assertEqual(collect.fetch_retry(get), 1)
        with patch("collect.us", side_effect=TimeoutError()) as get:
            with self.assertRaises(TimeoutError):
                collect.fetch_retry(get)
            self.assertEqual(get.call_count, 2)

    def test_yes_quote(self):
        slug = "will-china-invade-taiwan-by-december-31-2027"
        market = dict(slug=slug, active=True, outcomes='["Yes","No"]', clobTokenIds='["123","234"]', outcomePrices='["0.07","0.93"]', updatedAt="2026-01-01", endDate="2027-12-31T00:00:00Z")
        market.update(description="by December 31, 2027, 11:59 PM ET", endDate="2028-01-01T04:59:00Z")
        self.assertEqual(collect.quote(market, slug)["price"], .07)
        for key, value in (("active", False), ("slug", "wrong"), ("description", "by January 1, 2028"), ("outcomePrices", '["nan","0"]')):
            with self.assertRaises(ValueError):
                collect.quote({**market, key: value}, slug)

    @patch("collect.get", return_value="unavailable")
    def test_missing_is_not_clear(self, fetch):
        for method in [collect.japan, collect.coast, collect.us]:
            with self.assertRaises(ValueError):
                method()
