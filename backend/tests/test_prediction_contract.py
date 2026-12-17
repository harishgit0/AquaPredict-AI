import unittest
from unittest.mock import patch

import pandas as pd

from backend import app as app_module
from backend.prediction_contract import (
    PredictionValidationError,
    get_prediction_model,
    validate_prediction_output,
    validate_prediction_request,
)


def valid_request():
    return {
        "dataset": "quarterly_2021_2025",
        "location_id": "RJGW_0001",
        "target": "groundwater_level",
        "horizon": 2,
        "as_of_date": "2024-05-01",
        "include_intervals": True,
    }


def valid_result():
    return {
        "location_id": "RJGW_0001",
        "target": "groundwater_level",
        "unit": "m",
        "forecasts": [
            {"date": "2024-11-01", "value": 12.0, "lower_bound": 10.0, "upper_bound": 14.0},
            {"date": "2025-05-01", "value": 13.0, "lower_bound": 11.0, "upper_bound": 15.0},
        ],
        "model_metadata": {
            "model_version": "test-contract",
            "training_dataset": "quarterly_2021_2025",
            "training_data_through": "2024-05-01",
            "trained_at": "2024-06-01T12:00:00Z",
        },
    }


def history_fixture():
    return pd.DataFrame(
        {
            "Station": ["RJGW_0001", "RJGW_0001", "RJGW_0001"],
            "observation_date": pd.to_datetime(["2021-05-01", "2024-05-01", "2025-05-01"]),
            "water_level": [6.0, 8.0, 10.0],
        }
    )


class PredictionContractTests(unittest.TestCase):
    def test_request_schema_accepts_separate_quarterly_target(self):
        normalized = validate_prediction_request(valid_request())

        self.assertEqual(normalized["unit"], "m")
        self.assertEqual(normalized["target"], "groundwater_level")

    def test_rejects_invalid_horizon_date_target_and_monthly_ambiguity(self):
        invalid_requests = []
        invalid_horizon = valid_request()
        invalid_horizon["horizon"] = True
        invalid_requests.append(invalid_horizon)
        invalid_date = valid_request()
        invalid_date["as_of_date"] = "2024-02-30"
        invalid_requests.append(invalid_date)
        invalid_target = valid_request()
        invalid_target["target"] = "water_level"
        invalid_requests.append(invalid_target)
        invalid_dataset = valid_request()
        invalid_dataset["dataset"] = []
        invalid_requests.append(invalid_dataset)
        monthly_without_well_id = {
            "dataset": "monthly", "location_id": "Village A", "target": "water_level",
            "horizon": 1, "as_of_date": "2024-01-01",
        }
        invalid_requests.append(monthly_without_well_id)

        for payload in invalid_requests:
            with self.subTest(payload=payload), self.assertRaises(PredictionValidationError):
                validate_prediction_request(payload)

    def test_monthly_request_uses_registered_well_id(self):
        normalized = validate_prediction_request({
            "dataset": "monthly", "well_id": "mwell_0123456789abcdef01234567",
            "target": "water_level", "horizon": 6, "as_of_date": "2024-01-01",
        })

        self.assertEqual(normalized["location_id"], normalized["well_id"])
        self.assertEqual(normalized["unit"], "source_unit_unspecified")

    def test_output_schema_accepts_intervals_and_rejects_cutoff_leakage(self):
        prediction_request = validate_prediction_request(valid_request())
        result = valid_result()
        self.assertIs(validate_prediction_output(result, prediction_request), result)

        leaking = valid_result()
        leaking["model_metadata"]["training_data_through"] = "2024-11-01"
        with self.assertRaisesRegex(PredictionValidationError, "leak"):
            validate_prediction_output(leaking, prediction_request)

    def test_output_requires_complete_valid_prediction_intervals(self):
        prediction_request = validate_prediction_request(valid_request())
        invalid = valid_result()
        invalid["forecasts"][0]["upper_bound"] = None

        with self.assertRaisesRegex(PredictionValidationError, "both"):
            validate_prediction_output(invalid, prediction_request)

        invalid = valid_result()
        invalid["forecasts"][0]["value"] = float("inf")
        with self.assertRaisesRegex(PredictionValidationError, "finite"):
            validate_prediction_output(invalid, prediction_request)

    def test_endpoint_returns_pending_when_no_model_is_registered(self):
        app_module.app.config.update(TESTING=True)
        self.assertIsNone(get_prediction_model())
        with patch.object(app_module, "load_data", return_value=history_fixture()):
            response = app_module.app.test_client().post(
                "/api/v1/predictions", json=valid_request()
            )

        self.assertEqual(response.status_code, 501)
        self.assertEqual(response.get_json()["status"], "model_pending")
        self.assertNotIn("forecasts", response.get_json())

    def test_endpoint_returns_json_validation_and_history_errors(self):
        client = app_module.app.test_client()
        invalid = valid_request()
        invalid["horizon"] = 0
        self.assertEqual(client.post("/api/v1/predictions", json=invalid).status_code, 400)

        request_data = valid_request()
        request_data["location_id"] = "DOES_NOT_EXIST"
        with patch.object(app_module, "load_data", return_value=history_fixture()):
            response = client.post("/api/v1/predictions", json=request_data)
        self.assertEqual(response.status_code, 404)
        self.assertIn("error", response.get_json())


if __name__ == "__main__":
    unittest.main()
