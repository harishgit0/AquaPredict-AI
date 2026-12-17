from datetime import date, datetime
import math
from typing import Protocol


DATASET_TARGETS = {
    "monthly": {"target": "water_level", "unit": "source_unit_unspecified", "identity_field": "well_id"},
    "quarterly_1991_2020": {"target": "groundwater_level", "unit": "m", "location_field": "Station"},
    "quarterly_2021_2025": {"target": "groundwater_level", "unit": "m", "location_field": "Station"},
}


class PredictionValidationError(ValueError):
    pass


def _finite_number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


class PredictionModel(Protocol):
    def predict(self, request: dict, history: list[dict]) -> dict:
        """Return a result conforming to validate_prediction_output."""


_model_provider = None


def register_prediction_model(provider):
    global _model_provider
    if provider is not None and not callable(getattr(provider, "predict", None)):
        raise TypeError("Prediction provider must implement predict(request, history).")
    _model_provider = provider


def get_prediction_model():
    return _model_provider


def validate_prediction_request(payload):
    if not isinstance(payload, dict):
        raise PredictionValidationError("Request body must be a JSON object.")

    dataset = payload.get("dataset")
    if not isinstance(dataset, str) or dataset not in DATASET_TARGETS:
        raise PredictionValidationError("dataset must be one of the supported groundwater datasets.")

    spec = DATASET_TARGETS[dataset]
    target = payload.get("target")
    if target != spec["target"]:
        raise PredictionValidationError(
            f"target for {dataset} must be '{spec['target']}'. Dataset measurement semantics are kept separate."
        )

    location_id = payload.get("location_id")
    well_id = payload.get("well_id")
    if dataset == "monthly":
        if not isinstance(well_id, str) or not well_id.startswith("mwell_") or len(well_id) != 30:
            raise PredictionValidationError("well_id must be a registered monthly inferred well ID.")
        location_id = well_id
    elif not isinstance(location_id, str) or not location_id.strip() or len(location_id.strip()) > 120:
        raise PredictionValidationError("location_id must be a non-empty station identifier of at most 120 characters.")

    horizon = payload.get("horizon")
    if isinstance(horizon, bool) or not isinstance(horizon, int) or not 1 <= horizon <= 24:
        raise PredictionValidationError("horizon must be an integer from 1 to 24 forecast steps.")

    as_of_value = payload.get("as_of_date")
    try:
        as_of_date = date.fromisoformat(as_of_value)
        if as_of_date.isoformat() != as_of_value:
            raise ValueError
    except (TypeError, ValueError):
        raise PredictionValidationError("as_of_date must be a valid ISO date (YYYY-MM-DD).") from None
    if as_of_date > date.today():
        raise PredictionValidationError("as_of_date cannot be in the future.")

    include_intervals = payload.get("include_intervals", True)
    if not isinstance(include_intervals, bool):
        raise PredictionValidationError("include_intervals must be a boolean.")

    return {
        "dataset": dataset,
        "location_id": location_id.strip(),
        "well_id": well_id if dataset == "monthly" else None,
        "target": target,
        "unit": spec["unit"],
        "horizon": horizon,
        "as_of_date": as_of_date.isoformat(),
        "include_intervals": include_intervals,
    }


def validate_prediction_output(result, request_data):
    if not isinstance(result, dict):
        raise PredictionValidationError("Model output must be a JSON object.")
    identity_field = "well_id" if request_data["dataset"] == "monthly" else "location_id"
    expected = {
        identity_field: request_data["location_id"],
        "target": request_data["target"],
        "unit": request_data["unit"],
    }
    for field, value in expected.items():
        if result.get(field) != value:
            raise PredictionValidationError(f"Model output field '{field}' does not match the request contract.")

    forecasts = result.get("forecasts")
    if not isinstance(forecasts, list) or len(forecasts) != request_data["horizon"]:
        raise PredictionValidationError("forecasts must contain exactly one item per requested forecast step.")

    previous_date = date.fromisoformat(request_data["as_of_date"])
    for index, item in enumerate(forecasts):
        if not isinstance(item, dict):
            raise PredictionValidationError(f"forecasts[{index}] must be an object.")
        try:
            forecast_date = date.fromisoformat(item.get("date"))
            if forecast_date.isoformat() != item.get("date"):
                raise ValueError
        except (TypeError, ValueError):
            raise PredictionValidationError(f"forecasts[{index}].date must be an ISO date.") from None
        if forecast_date <= previous_date:
            raise PredictionValidationError("Forecast dates must be strictly increasing and after as_of_date.")
        previous_date = forecast_date
        value = item.get("value")
        if not _finite_number(value):
            raise PredictionValidationError(f"forecasts[{index}].value must be a finite number.")

        lower = item.get("lower_bound")
        upper = item.get("upper_bound")
        if (lower is None) != (upper is None):
            raise PredictionValidationError("Prediction interval must provide both lower_bound and upper_bound.")
        if lower is not None:
            if any(not _finite_number(bound) for bound in (lower, upper)):
                raise PredictionValidationError("Prediction interval bounds must be finite numbers.")
            if lower > value or value > upper:
                raise PredictionValidationError("Prediction interval must contain its predicted value.")

    metadata = result.get("model_metadata")
    if not isinstance(metadata, dict):
        raise PredictionValidationError("model_metadata is required.")
    for field in ("model_version", "training_dataset", "training_data_through", "trained_at"):
        if not isinstance(metadata.get(field), str) or not metadata[field].strip():
            raise PredictionValidationError(f"model_metadata.{field} is required.")
    if metadata["training_dataset"] != request_data["dataset"]:
        raise PredictionValidationError("Model training_dataset must match the requested dataset.")
    try:
        training_cutoff = date.fromisoformat(metadata["training_data_through"])
        trained_at = datetime.fromisoformat(metadata["trained_at"].replace("Z", "+00:00"))
    except ValueError:
        raise PredictionValidationError("Training metadata dates must use ISO date/time formats.") from None
    if training_cutoff.isoformat() != metadata["training_data_through"]:
        raise PredictionValidationError("model_metadata.training_data_through must be an ISO date.")
    if training_cutoff > date.fromisoformat(request_data["as_of_date"]):
        raise PredictionValidationError("Model training data extends beyond as_of_date and may leak future observations.")
    if trained_at.tzinfo is None:
        raise PredictionValidationError("model_metadata.trained_at must include a timezone.")

    return result
