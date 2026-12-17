import unittest

import pandas as pd

from backend.forecast_feasibility import audit_monthly_forecasting


def monthly_fixture():
    rows = []
    dates = [
        "01-01-2020", "01-02-2020", "01-03-2020", "01-04-2020", "01-05-2020",
        "01-06-2020", "01-07-2020", "01-01-2021", "01-07-2021", "01-01-2022",
    ]
    for index, observation_date in enumerate(dates):
        rows.append({
            "Date": observation_date,
            "Water Level": "" if index == 5 else str(index + 1),
            "Latitude": 26.0,
            "Longitude": 74.0,
            "Type of Well": "DW",
            "Agency": "Agency A",
            "Block": "Block A",
            "Grampanchayat": "GP A",
            "Village ": "Village A",
        })
    rows.extend([
        {"Date": "01-01-2020", "Water Level": "4", "Latitude": 27.0, "Longitude": 75.0,
         "Type of Well": "Hand Pump", "Agency": "Agency A", "Block": "Block B",
         "Grampanchayat": "GP B", "Village ": "Village B"},
        {"Date": "01-01-2021", "Water Level": "5", "Latitude": 27.0, "Longitude": 75.0,
         "Type of Well": "Hand Pump", "Agency": "Agency A", "Block": "Block B",
         "Grampanchayat": "GP B", "Village ": "Village B"},
        {"Date": "01-07-2021", "Water Level": "8", "Latitude": 26.1, "Longitude": 74.1,
         "Type of Well": "DW", "Agency": "Agency A", "Block": "Block A",
         "Grampanchayat": "GP A", "Village ": "Village A"},
    ])
    return pd.DataFrame(rows)


class ForecastFeasibilityTests(unittest.TestCase):
    def test_date_counts_well_counts_intervals_and_thresholds(self):
        summary, wells = audit_monthly_forecasting(monthly_fixture())
        dugwell = wells.loc[wells["well_type"].eq("DW")].iloc[0]
        pump = wells.loc[wells["well_type"].eq("HAND PUMP")].iloc[0]

        self.assertEqual(summary["unique_observation_dates"], 10)
        self.assertEqual(summary["well_identity"]["inferred_well_count"], 3)
        self.assertEqual(dugwell["unique_observation_dates"], 10)
        self.assertEqual(dugwell["valid_observation_count"], 9)
        self.assertEqual(dugwell["missing_measurement_count"], 1)
        self.assertEqual(dugwell["missing_measurement_percent"], 10.0)
        self.assertEqual(dugwell["unique_valid_observation_dates"], 9)
        self.assertEqual(dugwell["minimum_interval_days"], 29.0)
        self.assertEqual(dugwell["maximum_interval_days"], 184.0)
        self.assertEqual(pump["unique_valid_observation_dates"], 2)
        self.assertEqual(summary["observation_counts"]["wells_with_minimum_valid_observations"]["6"], 1)
        self.assertEqual(summary["observation_counts"]["wells_with_minimum_valid_observations"]["12"], 0)
        self.assertEqual(summary["observation_counts"]["wells_with_minimum_valid_observations"]["24"], 0)
        self.assertEqual(summary["observation_counts"]["wells_with_minimum_valid_observations"]["36"], 0)

    def test_duplicate_coordinate_type_and_identity_variants_are_reported(self):
        summary, _ = audit_monthly_forecasting(monthly_fixture())

        self.assertEqual(summary["well_identity"]["coordinate_type_groups_with_multiple_source_records"], 2)
        self.assertGreater(summary["identity_changes"]["same_administrative_label_with_multiple_coordinate_pairs"], 0)
        self.assertIn("not a source-issued well ID", summary["well_identity"]["inferred_identity"])

    def test_horizon_screen_requires_history_and_nearby_future_observation(self):
        summary, _ = audit_monthly_forecasting(monthly_fixture())

        six_month = summary["forecast_horizon_screen"]["6_month"]
        twelve_month = summary["forecast_horizon_screen"]["12_month"]
        self.assertEqual(six_month["minimum_prior_valid_observations"], 6)
        self.assertGreater(six_month["eligible_walk_forward_pairs"], 0)
        self.assertEqual(twelve_month["minimum_prior_valid_observations"], 12)
        self.assertEqual(twelve_month["eligible_walk_forward_pairs"], 0)

    def test_missing_required_source_fields_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "missing required columns"):
            audit_monthly_forecasting(pd.DataFrame({"Date": []}))


if __name__ == "__main__":
    unittest.main()
