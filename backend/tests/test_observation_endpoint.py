import unittest
from unittest.mock import patch

import pandas as pd

from backend import app as app_module


class ObservationEndpointTests(unittest.TestCase):
    def setUp(self):
        app_module.app.config.update(TESTING=True)
        self.client = app_module.app.test_client()

    def test_block_filter_is_literal_and_records_are_newest_first(self):
        frame = pd.DataFrame({
            "observation_date": pd.to_datetime(["2022-01-01", "2024-01-01", "2023-01-01"]),
            "water_level": [1.0, 3.0, 2.0],
            "location": ["Well A", "Well A", "Well B"],
            "measurement_type": ["Monthly source field: Water Level"] * 3,
            "Block": ["North (East)", "North (East)", "North West"],
            "Latitude": [26.0, 26.0, 27.0],
            "Longitude": [74.0, 74.0, 75.0],
        })

        with patch.object(app_module, "load_data", return_value=frame):
            response = self.client.get(
                "/api/v1/observations?dataset=monthly&block=%28&limit=10"
            )

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["count"], 2)
        self.assertEqual(
            [row["date"] for row in payload["records"]],
            ["2024-01-01", "2022-01-01"],
        )

    def test_block_filter_with_no_matches_returns_empty_records(self):
        frame = pd.DataFrame({
            "observation_date": pd.to_datetime(["2024-01-01"]),
            "water_level": [3.0],
            "location": ["Well A"],
            "measurement_type": ["Monthly source field: Water Level"],
            "Block": ["North Block"],
            "Latitude": [26.0],
            "Longitude": [74.0],
        })

        with patch.object(app_module, "load_data", return_value=frame):
            response = self.client.get(
                "/api/v1/observations?dataset=monthly&block=%5B"
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["records"], [])


if __name__ == "__main__":
    unittest.main()
