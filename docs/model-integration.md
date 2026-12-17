# Prediction Model Integration Contract

This interface is deliberately unconfigured. The prediction endpoint validates requests and historical inputs, then returns HTTP 501 until a real, reviewed model provider is registered. No fallback or substitute model exists.

## Dataset-specific targets

| `dataset` | Location identifier | `target` | `unit` |
| --- | --- | --- | --- |
| `monthly` | Registered inferred `well_id` | `water_level` | `source_unit_unspecified` |
| `quarterly_1991_2020` | Station | `groundwater_level` | `m` |
| `quarterly_2021_2025` | Station | `groundwater_level` | `m` |

The monthly source column is named `Water Level` and does not declare a unit. Keep it distinct from quarterly meter values. Do not train a shared target across these sources unless measurement semantics have been independently validated.

## Request

`POST /api/v1/predictions` accepts JSON:

```json
{
  "dataset": "quarterly_2021_2025",
  "location_id": "RJGW_0001",
  "target": "groundwater_level",
  "horizon": 4,
  "as_of_date": "2024-05-01",
  "include_intervals": true
}
```

Fields:

- `dataset`: one of the three identifiers above.
- `location_id`: required quarterly station identifier.
- `well_id`: required registered monthly inferred ID (format `mwell_<24 hex characters>`). Village + Block is not a unique well key and is not accepted for monthly prediction requests.
- `target`: must match the dataset-specific target in the table.
- `horizon`: integer from 1 to 24, interpreted as forecast steps. The provider chooses and documents its actual forecast dates; the API does not assume quarterly observations are evenly spaced.
- `as_of_date`: ISO date (`YYYY-MM-DD`) and not a future date. Only valid source observations dated on or before this cutoff are passed to the provider.
- `include_intervals`: optional boolean; defaults to `true`. It is a request preference, not a guarantee that the model supports intervals.

For the monthly dataset, replace `location_id` with a `well_id` returned by `GET /api/v1/wells?district=AJMER`. Do not send a Village + Block combination as a substitute. Registry entries with `identity_status: review_required` are rejected before provider invocation.

Unknown datasets, invalid fields, invalid dates, and unsupported target semantics return HTTP 400 with `status: invalid_request`. A well or station with no valid pre-cutoff history returns HTTP 404. A monthly inferred identity flagged for review returns HTTP 409. When no model is registered, a valid request returns HTTP 501 with `status: model_pending` and no forecast values.

Monthly IDs are generated from exact validated coordinates and normalized `Type of Well`; they are inferred, not official source IDs. Monthly wells with coordinate collisions, conflicting source labels, possible coordinate changes, or multiple same-date source rows receive `review_required` status and cannot be used for prediction until resolved. Registry endpoints and identity-status meanings are described in `docs/well-registry.md`.

## Provider interface

Implement an object with:

```python
class TeammateModel:
    def predict(self, request: dict, history: list[dict]) -> dict:
        ...
```

`request` is the normalized request documented above. For monthly data, `well_id` is the registered identity and `location_id` in the normalized form is set to that same ID for provider compatibility. `history` is a chronologically ordered list of `{ "date": "YYYY-MM-DD", "value": number }` records already isolated to that registry ID and `date <= as_of_date`. Do not read later observations from the repository or use them as features for a historical forecast. The provider owns its preprocessing and must document any additional feature sources and their timestamps.

To connect a validated provider, load it during application startup and call `register_prediction_model(provider)` from `backend.prediction_contract`. Keep the default provider unset in development until the teammate supplies the real artifact and metadata. Never register a test stub in the shipped app.

## Response

Successful results are validated before the API returns HTTP 200:

The response has top-level fields `status`, `target`, `unit`, `forecasts`, and `model_metadata`, plus `location_id` for quarterly stations or `well_id` for monthly registry identities.

Each `forecasts` item contains:

- `date`: unique, increasing ISO date after `as_of_date`.
- `value`: finite numeric prediction.
- `lower_bound` and `upper_bound`: optional finite numbers, supplied together and containing `value`.

`forecasts` must contain exactly `horizon` items. `model_metadata` requires `model_version`, `training_dataset`, `training_data_through`, and timezone-aware `trained_at`. The API rejects training data extending beyond the request cutoff. Invalid provider output or model execution errors return HTTP 502 and do not expose partial results.

## Validation and evaluation notes

- Use chronological train/validation/test splits. Fit all transformations on training data only.
- Record model version, code/artifact identifier, training data source and cutoff, feature definitions, target unit, forecast origin, and validation protocol.
- Report performance only after the teammate has validated it on a leakage-safe holdout. The API does not calculate or claim accuracy.
- Prediction intervals are optional and must be calibrated by the supplied model; do not derive them from this API's descriptive IQR analysis.
- The frontend comparison component accepts observed series and a validated contract response. It renders no forecast when the prediction response is absent.
