"""Only exact successful plans should be reused."""
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.main import create_app


class RouteCacheTests(unittest.TestCase):
    plan = {"start": {"lon": 77.38, "lat": 18.3836},
            "end": {"lon": 77.55, "lat": 18.3836}, "resolution": "regional"}

    def test_parameters_and_ordered_stops_are_part_of_cache_key(self):
        with TestClient(create_app()) as client:
            def post(**changes):
                return client.post("/api/expedition", json={**self.plan, **changes})
            first = post()
            self.assertEqual(first.headers["x-route-cache"], "MISS")
            repeat = post(slope_weight=5)
            self.assertEqual(repeat.headers["x-route-cache"], "HIT")
            self.assertEqual(repeat.content, first.content)
            with patch("backend.main.expedition", return_value={"status": "search_limit"}) as search:
                for params in [{"slope_weight": 20}, {"max_grade_deg": 16},
                               {"stops": [self.plan["start"]]}, {"resolution": "auto"}]:
                    for _ in range(2):
                        self.assertEqual(post(**params).json()["status"], "search_limit")
                self.assertEqual(search.call_count, 8)
                self.assertEqual(post().headers["x-route-cache"], "HIT")
            with patch("backend.main.monotonic", return_value=1e12):
                self.assertEqual(post().headers["x-route-cache"], "MISS")
