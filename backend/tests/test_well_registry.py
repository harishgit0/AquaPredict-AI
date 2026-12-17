import unittest
from unittest.mock import patch

import pandas as pd

from backend import app as app_module
from backend.well_registry import MonthlyWellRegistry


def registry_fixture():
    return pd.DataFrame([
        {"STATE": "Rajasthan", "District": "Ajmer", "Block": "Block A", "Grampanchayat": "GP A",
         "Village ": "Village A", "Latitude": 26.1, "Longitude": 74.1, "Type of Well": "Dugwell",
         "Agency": "GWD", "Date": "01-01-2020", "Water Level": 10.0},
        {"STATE": "Rajasthan", "District": "Ajmer", "Block": "Block A", "Grampanchayat": "GP A",
         "Village ": "Village A", "Latitude": 26.1, "Longitude": 74.1, "Type of Well": " dugwell ",
         "Agency": "GWD", "Date": "01-07-2020", "Water Level": 12.0},
        {"STATE": "Rajasthan", "District": "Ajmer", "Block": "Block A", "Grampanchayat": "GP A",
         "Village ": "Village A", "Latitude": 26.2, "Longitude": 74.2, "Type of Well": "Dugwell",
         "Agency": "GWD", "Date": "01-01-2020", "Water Level": 30.0},
        {"STATE": "Rajasthan", "District": "Ajmer", "Block": "Block A", "Grampanchayat": "GP A",
         "Village ": "Village C", "Latitude": 26.3, "Longitude": 74.3, "Type of Well": "Dugwell",
         "Agency": "GWD", "Date": "01-01-2020", "Water Level": 40.0},
        {"STATE": "Rajasthan", "District": "Ajmer", "Block": "Block A", "Grampanchayat": "GP A",
         "Village ": "Village C", "Latitude": 26.4, "Longitude": 74.4, "Type of Well": "Dugwell",
         "Agency": "GWD", "Date": "01-07-2021", "Water Level": 42.0},
        {"STATE": "Rajasthan", "District": "Ajmer", "Block": "Block B", "Grampanchayat": "GP B",
         "Village ": "Village B", "Latitude": 27.0, "Longitude": 75.0, "Type of Well": "Borewell",
         "Agency": "GWD", "Date": "01-01-2020", "Water Level": 5.0},
        {"STATE": "Rajasthan", "District": "Ajmer", "Block": "Block C", "Grampanchayat": "GP C",
         "Village ": "Village D", "Latitude": 27.0, "Longitude": 75.0, "Type of Well": "Dugwell",
         "Agency": "GWD", "Date": "01-01-2020", "Water Level": 7.0},
    ])


class WellRegistryTests(unittest.TestCase):
    def test_ids_are_deterministic_under_row_reordering_and_type_normalization(self):
        source = registry_fixture()
        first = MonthlyWellRegistry(source)
        reordered = MonthlyWellRegistry(source.sample(frac=1, random_state=4))

        self.assertEqual(set(first.profiles), set(reordered.profiles))
        profile = next(item for item in first.profiles.values() if item["latitude"] == 26.1)
        self.assertEqual(profile["source_record_count"], 2)
        self.assertEqual(profile["official_well_id"], None)

    def test_shared_village_block_never_merges_different_coordinate_type_ids(self):
        registry = MonthlyWellRegistry(registry_fixture())
        at_village = [
            well for well in registry.profiles.values()
            if "Village A" in well["source_attribute_variants"]["Village"]
        ]

        self.assertEqual(len(at_village), 2)
        histories = [registry.history(well["well_id"]) for well in at_village]
        self.assertEqual(sorted(len(history) for history in histories), [1, 2])
        self.assertEqual(
            {record["Water Level"] for history in histories for record in history},
            {10.0, 12.0, 30.0},
        )

    def test_coordinate_and_admin_collisions_are_review_required(self):
        registry = MonthlyWellRegistry(registry_fixture())
        same_date_multipoint = [
            profile for profile in registry.profiles.values()
            if profile["latitude"] in {26.1, 26.2}
        ]
        changed_location = next(
            profile for profile in registry.profiles.values() if profile["latitude"] == 26.4
        )
        coordinate_collision = next(
            profile for profile in registry.profiles.values() if profile["latitude"] == 27.0
            and profile["well_type"] == "BOREWELL"
        )

        self.assertTrue(all(profile["identity_status"] == "review_required" for profile in same_date_multipoint))
        self.assertIn("multiple_coordinate_wells_share_admin_label_on_same_date", same_date_multipoint[0]["identity_conflicts"])
        self.assertIn("possible_coordinate_change_under_admin_label", changed_location["identity_conflicts"])
        self.assertIn("coordinate_collision_with_other_well_type", coordinate_collision["identity_conflicts"])

    def test_invalid_coordinates_are_not_registered(self):
        source = registry_fixture()
        source.loc[0, "Latitude"] = 91
        registry = MonthlyWellRegistry(source)

        self.assertNotIn("91.0", [str(profile["latitude"]) for profile in registry.profiles.values()])
        self.assertEqual(registry.invalid_identity_record_count, 1)

    def test_list_history_and_identity_endpoints_keep_history_isolated(self):
        registry = MonthlyWellRegistry(registry_fixture())
        app_module.app.config.update(TESTING=True)
        client = app_module.app.test_client()
        with patch.object(app_module, "get_monthly_well_registry", return_value=registry):
            listed = client.get("/api/v1/wells?district=AJMER")
            well = next(item for item in listed.get_json()["wells"] if item["latitude"] == 26.1)
            identity = client.get(f"/api/v1/wells/{well['well_id']}/identity")
            history = client.get(f"/api/v1/wells/{well['well_id']}/observations")

        self.assertEqual(listed.status_code, 200)
        self.assertEqual(identity.get_json()["identity_kind"], "inferred_coordinate_type_id")
        self.assertEqual(history.get_json()["count"], 2)
        self.assertEqual({row["Latitude"] for row in history.get_json()["records"]}, {26.1})

    def test_monthly_prediction_pending_uses_registry_history(self):
        registry = MonthlyWellRegistry(registry_fixture().iloc[[0, 1]])
        well_id = next(iter(registry.profiles))
        payload = {
            "dataset": "monthly", "well_id": well_id, "target": "water_level",
            "horizon": 6, "as_of_date": "2021-01-01",
        }
        with patch.object(app_module, "get_monthly_well_registry", return_value=registry):
            response = app_module.app.test_client().post("/api/v1/predictions", json=payload)

        self.assertEqual(response.status_code, 501)
        self.assertEqual(response.get_json()["status"], "model_pending")
        self.assertNotIn("forecasts", response.get_json())

    def test_review_required_identity_is_rejected_by_prediction_endpoint(self):
        registry = MonthlyWellRegistry(registry_fixture())
        profile = next(item for item in registry.profiles.values() if item["latitude"] == 26.1)
        payload = {
            "dataset": "monthly", "well_id": profile["well_id"], "target": "water_level",
            "horizon": 6, "as_of_date": "2024-01-01",
        }
        with patch.object(app_module, "get_monthly_well_registry", return_value=registry):
            response = app_module.app.test_client().post("/api/v1/predictions", json=payload)

        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.get_json()["status"], "well_identity_review_required")


if __name__ == "__main__":
    unittest.main()
