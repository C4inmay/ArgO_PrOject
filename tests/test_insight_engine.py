from __future__ import annotations

import sys
import unittest
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.insight_engine import compute_insights, generate_insight_text


class InsightEngineTests(unittest.TestCase):
    def test_compute_insights_returns_expected_structure(self) -> None:
        frame = pd.DataFrame(
            {
                "TEMP": [28.0, 27.5, 27.0, 26.5, 26.0, 25.5] * 5,
                "month": [1, 2, 3, 4, 5, 6] * 5,
                "LATITUDE": [5, 6, 7, 8, 9, 10] * 5,
                "LONGITUDE": [70, 71, 72, 73, 74, 75] * 5,
                "PRES": [0, 50, 100, 150, 200, 250] * 5,
            }
        )

        insights = compute_insights(frame, "TEMP")

        self.assertIn("mean", insights)
        self.assertIn("std", insights)
        self.assertIn("trend", insights)
        self.assertIn("depth_behavior", insights)
        self.assertIn("correlation", insights)
        self.assertEqual(insights["trend"], "decreasing")
        self.assertEqual(insights["depth_behavior"], "decreases with depth")
        self.assertEqual(insights["status"], "ok")

    def test_generate_insight_text_handles_small_samples(self) -> None:
        frame = pd.DataFrame(
            {
                "PSAL": [35.1, 35.2, 35.0, 35.3, 35.15],
                "month": [1, 2, 3, 4, 5],
                "LATITUDE": [10, 11, 12, 13, 14],
                "LONGITUDE": [80, 81, 82, 83, 84],
                "PRES": [0, 20, 40, 60, 80],
            }
        )

        insights = compute_insights(frame, "PSAL")
        text = generate_insight_text(insights, "PSAL")

        self.assertEqual(insights["status"], "limited")
        self.assertNotIn("limited sample", text.lower())
        self.assertNotIn("observations", text.lower())

    def test_empty_frame_returns_safe_message(self) -> None:
        frame = pd.DataFrame(columns=["TEMP", "month", "LATITUDE", "LONGITUDE", "PRES"])

        insights = compute_insights(frame, "TEMP")
        text = generate_insight_text(insights, "TEMP")

        self.assertEqual(insights["status"], "insufficient")
        self.assertEqual(text, "No sufficient data to generate insights")

    def test_compare_intent_generates_query_aware_text(self) -> None:
        frame = pd.DataFrame(
            {
                "PSAL": [35.20, 35.21, 35.22, 35.23, 35.24, 35.25, 35.23, 35.24] * 4,
                "month": [1, 1, 1, 1, 2, 2, 2, 2] * 4,
                "LATITUDE": [10, 11, 12, 13, 10, 11, 12, 13] * 4,
                "LONGITUDE": [80, 81, 82, 83, 80, 81, 82, 83] * 4,
                "PRES": [0, 10, 20, 30, 0, 10, 20, 30] * 4,
            }
        )
        aggregated = pd.DataFrame(
            {
                "month": [1, 2],
                "PSAL": [35.215, 35.240],
                "month_label": ["Jan", "Feb"],
            }
        )
        parsed = {"intent": "compare", "months": [1, 2], "regions": []}

        insights = compute_insights(frame, "PSAL", parsed=parsed, aggregated=aggregated)
        text = generate_insight_text(insights, "PSAL", parsed=parsed)

        self.assertIn("minimal variation", text.lower())
        self.assertIn("feb", text.lower())
        self.assertIn("negligible", text.lower())
        self.assertNotIn("observations", text.lower())

    def test_trend_intent_generates_trend_specific_text(self) -> None:
        frame = pd.DataFrame(
            {
                "TEMP": [24.0, 24.5, 25.1, 26.0, 27.0, 28.2] * 6,
                "month": [1, 2, 3, 4, 5, 6] * 6,
                "LATITUDE": [5, 6, 7, 8, 9, 10] * 6,
                "LONGITUDE": [70, 71, 72, 73, 74, 75] * 6,
                "PRES": [0, 20, 40, 60, 80, 100] * 6,
            }
        )
        parsed = {"intent": "trend", "months": [], "regions": []}

        insights = compute_insights(frame, "TEMP", parsed=parsed)
        text = generate_insight_text(insights, "TEMP", parsed=parsed)

        self.assertIn("clear increasing trend", text.lower())
        self.assertNotIn("observations", text.lower())


if __name__ == "__main__":
    unittest.main()
