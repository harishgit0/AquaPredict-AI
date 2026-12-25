from pathlib import Path

from functools import lru_cache
import math
import os

import pandas as pd
from flask import Flask, jsonify, request
from flask_cors import CORS

from backend.data_analysis import build_data_quality, build_group_analysis
from backend.prediction_contract import (
    DATASET_TARGETS,
    PredictionValidationError,
    get_prediction_model,
    validate_prediction_output,
    validate_prediction_request,
)
from backend.well_registry import load_registry

app = Flask(__name__)
CORS(app)

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data" / "raw" / "groundwater"

FILES = {
    "monthly": "rajasthan_gw_manual_monthly_2011_2024.csv",
    "quarterly_1991_2020": "rajasthan_gw_manual_quarterly_1991_2020.csv",
    "quarterly_2021_2025": "rajasthan_gw_manual_quarterly_2021_2025.csv",
}


@lru_cache(maxsize=1)
def get_monthly_well_registry():
    return load_registry(DATA_DIR / FILES["monthly"])


def load_data(dataset):
    if dataset not in FILES:
        raise ValueError("Unknown dataset")

    path = DATA_DIR / FILES[dataset]
    if not path.exists():
        raise FileNotFoundError(path.name)

    df = pd.read_csv(path, low_memory=False)
    df.columns = df.columns.astype("string").str.strip()

    df["District"] = df["District"].astype("string").str.strip().str.upper()
    df = df[df["District"] == "AJMER"].copy()

    if dataset == "monthly":
        df["observation_date"] = pd.to_datetime(
            df["Date"], format="%d-%m-%Y", errors="coerce"
        )
        df["water_level"] = pd.to_numeric(
            df["Water Level"], errors="coerce"
        )
        df["location"] = df["Village"].astype("string")
        df["measurement_type"] = "Monthly source field: Water Level"
    else:
        df["observation_date"] = pd.to_datetime(
            df["Data Acquisition Time"],
            format="%d-%m-%Y %H:%M",
            errors="coerce"
        )
        df["water_level"] = pd.to_numeric(
            df["Groundwater Level Quarterly Manual (meter)"],
            errors="coerce"
        )
        df["location"] = df["Station"].astype("string")
        df["measurement_type"] = "Quarterly groundwater level (meter)"

    return df


@app.get("/api/health")
def health():
    return jsonify({
        "status": "ok",
        "project": "AquaPredict AI"
    })


@app.get("/api/v1/summary")
def summary():
    result = {}

    for name in FILES:
        df = load_data(name)
        dates = df["observation_date"].dropna()

        result[name] = {
            "ajmer_records": int(len(df)),
            "valid_dates": int(len(dates)),
            "earliest": dates.min().strftime("%Y-%m-%d") if len(dates) else None,
            "latest": dates.max().strftime("%Y-%m-%d") if len(dates) else None,
            "locations": int(df["location"].nunique()),
            "valid_levels": int(df["water_level"].notna().sum())
        }

    return jsonify(result)


@app.get("/api/v1/observations")
def observations():
    dataset = request.args.get("dataset", "quarterly_2021_2025")
    limit = max(1, min(request.args.get("limit", 500, type=int), 5000))

    try:
        df = load_data(dataset)

        if "block" in request.args and "Block" in df.columns:
            block = request.args["block"].strip()
            df = df[
                df["Block"].astype("string").str.contains(
                    block, case=False, na=False, regex=False
                )
            ]

        df = df.dropna(subset=["observation_date", "water_level"])
        df = df.sort_values("observation_date", ascending=False).head(limit)

        records = []

        for _, row in df.iterrows():
            lat = pd.to_numeric(row.get("Latitude"), errors="coerce")
            lon = pd.to_numeric(row.get("Longitude"), errors="coerce")

            records.append({
                "date": row["observation_date"].strftime("%Y-%m-%d"),
                "location": str(row["location"]),
                "water_level": float(row["water_level"]),
                "measurement_type": row["measurement_type"],
                "block": str(row.get("Block", "")),
                "latitude": float(lat) if pd.notna(lat) else None,
                "longitude": float(lon) if pd.notna(lon) else None
            })

        return jsonify({
            "dataset": dataset,
            "count": len(records),
            "records": records
        })

    except (ValueError, FileNotFoundError) as error:
        return jsonify({"error": str(error)}), 400


@app.get("/api/v1/data-quality")
def data_quality():
    dataset = request.args.get("dataset", "all")
    selected = list(FILES) if dataset == "all" else [dataset]
    if any(name not in FILES for name in selected):
        return jsonify({"error": "Unknown dataset"}), 400

    try:
        return jsonify({name: build_data_quality(load_data(name), name) for name in selected})
    except FileNotFoundError as error:
        return jsonify({"error": str(error)}), 400


@app.get("/api/v1/analysis")
def analysis():
    dataset = request.args.get("dataset", "quarterly_2021_2025")
    if dataset not in FILES:
        return jsonify({"error": "Unknown dataset"}), 400
    default_group = "block" if dataset == "monthly" else "Station"
    group_by = request.args.get("group_by", default_group)
    limit = max(1, min(request.args.get("limit", 100, type=int), 500))

    try:
        result = build_group_analysis(load_data(dataset), dataset, group_by, limit)
        return jsonify(result)
    except (FileNotFoundError, ValueError) as error:
        return jsonify({"error": str(error)}), 400


@app.get("/api/v1/stations")
def stations():
    dataset = request.args.get("dataset", "quarterly_2021_2025")

    try:
        df = load_data(dataset)

        if "Station" not in df.columns:
            return jsonify({
                "message": "Station IDs are unavailable in this dataset.",
                "stations": []
            })

        df["Latitude"] = pd.to_numeric(df["Latitude"], errors="coerce")
        df["Longitude"] = pd.to_numeric(df["Longitude"], errors="coerce")

        df = df.dropna(subset=["Latitude", "Longitude"])
        df = df[
            df["Latitude"].between(-90, 90)
            & df["Longitude"].between(-180, 180)
        ]

        result = df.groupby("Station").agg(
            latitude=("Latitude", "first"),
            longitude=("Longitude", "first"),
            observations=("Station", "size"),
            block=("Block", "first")
        ).reset_index()

        return jsonify(result.to_dict(orient="records"))

    except (ValueError, FileNotFoundError) as error:
        return jsonify({"error": str(error)}), 400


@app.get("/api/v1/wells")
def monthly_wells():
    dataset = request.args.get("dataset", "monthly")
    if dataset != "monthly":
        return jsonify({"error": "The well registry currently supports the monthly source only."}), 400
    district = request.args.get("district", "AJMER")
    if district.casefold() == "all":
        district = None
    status = request.args.get("status")
    if status and status not in {"inferred_unambiguous", "review_required"}:
        return jsonify({"error": "status must be inferred_unambiguous or review_required."}), 400
    limit = max(1, min(request.args.get("limit", 1000, type=int), 10000))
    wells, total = get_monthly_well_registry().list_wells(district, status, limit)
    return jsonify({"dataset": dataset, "district": district or "all", "count": len(wells), "total": total, "wells": wells})


@app.get("/api/v1/wells/identity-status")
def monthly_well_identity_status():
    return jsonify(get_monthly_well_registry().summary())


@app.get("/api/v1/wells/<well_id>/identity")
def monthly_well_identity(well_id):
    profile = get_monthly_well_registry().get_well(well_id)
    if profile is None:
        return jsonify({"error": "Registered well ID was not found."}), 404
    return jsonify({
        "well_id": profile["well_id"],
        "official_well_id": profile["official_well_id"],
        "identity_kind": profile["identity_kind"],
        "identity_status": profile["identity_status"],
        "identity_confidence": profile["identity_confidence"],
        "identity_conflicts": profile["identity_conflicts"],
        "latitude": profile["latitude"],
        "longitude": profile["longitude"],
        "well_type": profile["well_type"],
        "source_attribute_variants": profile["source_attribute_variants"],
    })


@app.get("/api/v1/wells/<well_id>/observations")
def monthly_well_observations(well_id):
    registry = get_monthly_well_registry()
    if registry.get_well(well_id) is None:
        return jsonify({"error": "Registered well ID was not found."}), 404
    as_of_date = request.args.get("as_of_date")
    if as_of_date:
        try:
            parsed_date = pd.to_datetime(as_of_date, format="%Y-%m-%d", errors="raise")
            if parsed_date.strftime("%Y-%m-%d") != as_of_date:
                raise ValueError
        except (TypeError, ValueError):
            return jsonify({"error": "as_of_date must be a valid ISO date (YYYY-MM-DD)."}), 400
    records = registry.history(well_id, as_of_date)
    return jsonify({"well_id": well_id, "count": len(records), "records": records})


@app.post("/api/v1/predictions")
def predictions():
    payload = request.get_json(silent=True)
    try:
        prediction_request = validate_prediction_request(payload)
    except PredictionValidationError as error:
        return jsonify({"status": "invalid_request", "error": str(error)}), 400

    try:
        dataset = prediction_request["dataset"]
        if dataset == "monthly":
            registry = get_monthly_well_registry()
            profile = registry.get_well(prediction_request["well_id"])
            if profile is None:
                return jsonify({"status": "well_not_found", "error": "Registered monthly well ID was not found."}), 404
            profile_districts = profile["source_attribute_variants"].get("District", [])
            if not any(str(value).strip().casefold() == "ajmer" for value in profile_districts):
                return jsonify({"status": "well_not_found", "error": "Monthly prediction is currently limited to registered Ajmer wells."}), 404
            if profile["identity_status"] != "inferred_unambiguous":
                return jsonify({"status": "well_identity_review_required", "error": "This inferred well identity is ambiguous and is not eligible for prediction."}), 409
            source_history = registry.history(prediction_request["well_id"], prediction_request["as_of_date"])
            history = []
            for record in source_history:
                value = pd.to_numeric(record.get("Water Level"), errors="coerce")
                if record["observation_date"] and pd.notna(value) and math.isfinite(float(value)):
                    history.append({"date": record["observation_date"], "value": float(value)})
        else:
            df = load_data(dataset)
            location_field = DATASET_TARGETS[dataset]["location_field"]
            locations = df[location_field].astype("string").str.strip()
            selected = locations.eq(prediction_request["location_id"])
            history_frame = df.loc[selected & (df["observation_date"] <= pd.Timestamp(prediction_request["as_of_date"]))].copy()
            history_frame = history_frame.dropna(subset=["observation_date", "water_level"])
            if history_frame.empty:
                return jsonify({"status": "location_or_history_not_found", "error": "No valid observations for this location on or before as_of_date."}), 404
            history_frame = history_frame[
                history_frame["water_level"].map(lambda value: pd.notna(value) and float("-inf") < float(value) < float("inf"))
            ]
            if history_frame.empty:
                return jsonify({"status": "location_or_history_not_found", "error": "No valid observations for this location on or before as_of_date."}), 404
            history_frame = history_frame.sort_values("observation_date")
            history = [
                {"date": row.observation_date.strftime("%Y-%m-%d"), "value": float(row.water_level)}
                for row in history_frame.itertuples()
            ]
        if not history:
            return jsonify({"status": "location_or_history_not_found", "error": "No valid observations for this location on or before as_of_date."}), 404
    except FileNotFoundError as error:
        return jsonify({"status": "dataset_unavailable", "error": str(error)}), 400

    provider = get_prediction_model()
    if provider is None:
        return jsonify({
            "status": "model_pending",
            "message": "No validated prediction model is registered. Prediction values are unavailable.",
            "dataset": dataset,
            "target": prediction_request["target"],
            "unit": prediction_request["unit"],
        }), 501

    try:
        result = provider.predict(prediction_request, history)
        validate_prediction_output(result, prediction_request)
    except PredictionValidationError as error:
        app.logger.error("Prediction provider returned invalid output: %s", error)
        return jsonify({"status": "invalid_model_output", "error": "The registered model response did not meet the prediction contract."}), 502
    except Exception:
        app.logger.exception("Prediction model execution failed")
        return jsonify({"status": "model_execution_error", "error": "The registered prediction model failed to produce a result."}), 502

    return jsonify({"status": "ok", **result})


@app.post("/api/v1/recharge-assessment")
def recharge_assessment():
    return jsonify({
        "status": "spatial_data_pending",
        "message": "Validated spatial layers are required for recharge assessment."
    }), 501


if __name__ == "__main__":
    port = int(os.environ.get("AQUAPREDICT_PORT", "5000"))
    app.run(host="127.0.0.1", port=port, debug=False)
