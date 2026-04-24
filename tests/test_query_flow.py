from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.main import app


class QueryFlowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.client = TestClient(app)

    def assert_chart_type(self, payload: dict, expected_type: str) -> None:
        self.assertIn("chart", payload)
        self.assertIsInstance(payload["chart"], dict)
        self.assertTrue(payload["chart"].get("data"))
        self.assertEqual(payload["chart"]["data"][0]["type"], expected_type)

    def test_average_temperature_2023(self) -> None:
        response = self.client.post("/query", json={"query": "average temperature in 2023"})
        payload = response.json()

        self.assertEqual(response.status_code, 200)
        self.assertIn("Average temperature is", payload["text_answer"])
        self.assertIn("insight", payload)
        self.assertIsInstance(payload["insight"], str)
        self.assertIn("average temperature", payload["insight"].lower())
        self.assert_chart_type(payload, "bar")

    def test_monthly_temperature_trend_2023(self) -> None:
        response = self.client.post("/query", json={"query": "monthly temperature trend 2023"})
        payload = response.json()

        self.assertEqual(response.status_code, 200)
        self.assertIn("monthly temperature", payload["text_answer"].lower())
        self.assert_chart_type(payload, "scatter")

    def test_temperature_distribution_2023(self) -> None:
        response = self.client.post("/query", json={"query": "temperature distribution 2023"})
        payload = response.json()

        self.assertEqual(response.status_code, 200)
        self.assertIn("distribution", payload["text_answer"].lower())
        self.assert_chart_type(payload, "histogram")

    def test_temperature_vs_latitude_2023(self) -> None:
        response = self.client.post("/query", json={"query": "temperature vs latitude 2023"})
        payload = response.json()

        self.assertEqual(response.status_code, 200)
        self.assertIn("latitude", payload["text_answer"].lower())
        self.assert_chart_type(payload, "scatter")

    def test_temperature_map_2023(self) -> None:
        response = self.client.post("/query", json={"query": "temperature map 2023"})
        payload = response.json()

        self.assertEqual(response.status_code, 200)
        self.assertIn("map", payload["text_answer"].lower())
        self.assert_chart_type(payload, "scattergeo")

    def test_temperature_vs_depth(self) -> None:
        response = self.client.post("/query", json={"query": "temperature vs depth"})
        payload = response.json()

        self.assertEqual(response.status_code, 200)
        self.assertIn("depth profile", payload["text_answer"].lower())
        self.assert_chart_type(payload, "scatter")

    def test_average_temperature_at_depth_100_2023(self) -> None:
        response = self.client.post("/query", json={"query": "average temperature at depth 100 m in 2023"})
        payload = response.json()

        self.assertEqual(response.status_code, 200)
        self.assertIn("Average temperature is", payload["text_answer"])
        self.assert_chart_type(payload, "bar")

    def test_invalid_year_short_circuits_fetch(self) -> None:
        with patch("app.data_engine.get_data_for_query") as mocked_fetch:
            response = self.client.post("/query", json={"query": "average salinity in 2099"})
            payload = response.json()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(payload["text_answer"], "No data available for the requested year.")
        self.assertEqual(payload["insight"], "No sufficient data to generate insights")
        self.assertEqual(payload["chart"], {})
        mocked_fetch.assert_not_called()

    def test_invalid_depth(self) -> None:
        response = self.client.post("/query", json={"query": "temperature at depth 99999 m"})
        payload = response.json()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(payload["text_answer"], "Invalid depth.")
        self.assertEqual(payload["chart"], {})

    def test_invalid_latitude_range(self) -> None:
        response = self.client.post("/query", json={"query": "latitude between 100 and 200"})
        payload = response.json()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(payload["text_answer"], "Invalid latitude range.")
        self.assertEqual(payload["chart"], {})


if __name__ == "__main__":
    unittest.main()
