import unittest
from unittest.mock import patch

import pandas as pd

from backend import app as app_module
from backend.data_analysis import build_data_quality, build_group_analysis


def quarterly_fixture():
    return pd.DataFrame(
        {
            "District": ["AJMER"] * 5,
            "Station": ["A", "A", "A", "A", "B"],
            "Block": ["North", "North", "North", "North", "South"],
            "Latitude": [26.5, 26.5, 26.5, 95, 27.0],
            "Longitude": [74.7, 74.7, 74.7, 75.0, 75.0],
            "Groundwater Level Quarterly Manual (meter)": ["1", "2", "2", "100", "bad"],
            "observation_date": pd.to_datetime(
                ["2021-01-01", "2021-05-01", "2021-05-01", "2022-01-01", "2021-01-01"]
            ),
        }
    )


class DataAnalysisTests(unittest.TestCase):
    def test_quality_flags_duplicates_outliers_and_invalid_coordinates(self):
        quality = build_data_quality(quarterly_fixture(), "quarterly_2021_2025")

        self.assertEqual(quality["records"], 5)
        self.assertEqual(quality["duplicates"]["duplicate_groups"], 1)
        self.assertEqual(quality["duplicates"]["duplicate_rows_involved"], 2)
        self.assertEqual(quality["measurements"]["non_numeric_values"], 1)
        self.assertEqual(quality["measurements"]["iqr_outlier_flags"], 1)
        self.assertEqual(quality["coordinates"]["out_of_range_latitude"], 1)
        self.assertEqual(quality["coordinates"]["valid_pair_count"], 4)
        self.assertEqual(quality["date_coverage"]["earliest"], "2021-01-01")

    def test_group_analysis_is_descriptive_and_requires_three_dates(self):
        result = build_group_analysis(quarterly_fixture(), "quarterly_2021_2025", "Station")
        by_station = {row["group"]: row for row in result["groups"]}

        self.assertIsNotNone(by_station["A"]["descriptive_trend"])
        self.assertEqual(by_station["A"]["descriptive_trend"]["raw_value_direction"], "increasing")
        self.assertIsNone(by_station["B"]["descriptive_trend"])
        self.assertIn("not a forecast", by_station["A"]["descriptive_trend"]["interpretation"])

    def test_non_finite_measurements_are_flagged_and_excluded_from_summaries(self):
        frame = quarterly_fixture()
        frame.loc[4, "Groundwater Level Quarterly Manual (meter)"] = "inf"

        quality = build_data_quality(frame, "quarterly_2021_2025")
        analysis = build_group_analysis(frame, "quarterly_2021_2025", "Station")
        station_b = next(row for row in analysis["groups"] if row["group"] == "B")

        self.assertEqual(quality["measurements"]["non_finite_values"], 1)
        self.assertEqual(station_b["valid_measurements"], 0)
        self.assertIsNone(station_b["mean"])

    def test_data_quality_endpoint_returns_selected_dataset(self):
        app_module.app.config.update(TESTING=True)
        with patch.object(app_module, "load_data", return_value=quarterly_fixture()):
            response = app_module.app.test_client().get(
                "/api/v1/data-quality?dataset=quarterly_2021_2025"
            )

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["quarterly_2021_2025"]["records"], 5)

    def test_analysis_endpoint_and_invalid_group(self):
        app_module.app.config.update(TESTING=True)
        client = app_module.app.test_client()
        with patch.object(app_module, "load_data", return_value=quarterly_fixture()):
            response = client.get("/api/v1/analysis?dataset=quarterly_2021_2025&group_by=Station")
            invalid = client.get("/api/v1/analysis?dataset=quarterly_2021_2025&group_by=Village")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["group_by"], "Station")
        self.assertEqual(invalid.status_code, 400)

    def test_unknown_dataset_is_rejected(self):
        response = app_module.app.test_client().get("/api/v1/data-quality?dataset=unknown")

        self.assertEqual(response.status_code, 400)


if __name__ == "__main__":
    unittest.main()
