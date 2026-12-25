
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[2]

SPLIT_PATH = (
    ROOT / "data/processed/splits_v3/horizon_2_validation.csv"
)
PREDICTION_PATH = (
    ROOT / "data/processed/predictions_v3/"
    "xgboost_horizon_2_validation_v3.csv"
)
CURATED_PATH = (
    ROOT / "data/processed/ajmer_monthly_curated_v3.csv"
)

REPORT_DIR = ROOT / "reports"
REPORT_DIR.mkdir(parents=True, exist_ok=True)


def verify_alignment(split, predictions):
    if len(split) != len(predictions):
        raise ValueError("Split and prediction row counts do not match.")

    checks = {
        "Origin_Date": "Origin_Date",
        "Target_Date": "Target_Date",
        "Block": "Block",
        "Target_Water_Level": "Actual",
    }

    for split_col, pred_col in checks.items():
        left = split[split_col].fillna("__MISSING__").astype(str)
        right = predictions[pred_col].fillna("__MISSING__").astype(str)

        if not left.equals(right):
            raise ValueError(
                f"Row alignment failed: {split_col} vs {pred_col}"
            )


def classify_direction(first_change, second_change):
    if np.isclose(first_change, 0) or np.isclose(second_change, 0):
        return "FLAT_OR_NO_CLEAR_DIRECTION"

    if first_change * second_change < 0:
        return "DIRECTION_REVERSAL"

    return "SAME_DIRECTION"


def main():
    split = pd.read_csv(SPLIT_PATH)
    predictions = pd.read_csv(PREDICTION_PATH)
    curated = pd.read_csv(CURATED_PATH)

    verify_alignment(split, predictions)

    split["Origin_Date"] = pd.to_datetime(split["Origin_Date"])
    split["Target_Date"] = pd.to_datetime(split["Target_Date"])
    curated["Date"] = pd.to_datetime(curated["Date"])

    # One chronological history per provisional well.
    histories = {
        well_id: group.sort_values("Date")
        for well_id, group in curated.groupby("Provisional_Well_ID")
        if pd.notna(well_id)
    }

    records = []
    missing_intermediate = []

    for i, row in split.iterrows():
        well_id = row["Provisional_Well_ID"]
        history = histories.get(well_id)

        if history is None:
            missing_intermediate.append(i)
            continue

        future = history[
            (history["Date"] > row["Origin_Date"])
            & (history["Date"] <= row["Target_Date"])
        ].sort_values("Date")

        # H2 must have exactly two subsequent observations:
        # the intermediate observation and the target observation.
        if len(future) != 2 or future.iloc[-1]["Date"] != row["Target_Date"]:
            missing_intermediate.append(i)
            continue

        origin_value = float(row["Water_Level_Lag_1"])
        intermediate_value = float(future.iloc[0]["Water Level"])
        target_value = float(future.iloc[1]["Water Level"])

        # Verify that the curated target agrees with the validation target.
        prediction_actual = float(predictions.iloc[i]["Actual"])

        if not np.isclose(target_value, prediction_actual):
            raise ValueError(
                f"Target mismatch for {well_id}, "
                f"{row['Target_Date'].date()}"
            )

        first_change = intermediate_value - origin_value
        second_change = target_value - intermediate_value
        total_change = target_value - origin_value

        xgb_prediction = float(
            predictions.iloc[i]["XGBoost_Prediction"]
        )
        persistence_prediction = float(
            predictions.iloc[i]["Persistence_Prediction"]
        )

        records.append({
            "Provisional_Well_ID": well_id,
            "Block": row["Block"],
            "Origin_Date": row["Origin_Date"],
            "Intermediate_Date": future.iloc[0]["Date"],
            "Target_Date": row["Target_Date"],
            "Origin_Value": origin_value,
            "Intermediate_Value": intermediate_value,
            "Target_Value": target_value,
            "Origin_to_Intermediate_Change": first_change,
            "Intermediate_to_Target_Change": second_change,
            "Origin_to_Target_Change": total_change,
            "First_Change_Absolute": abs(first_change),
            "Direction_Pattern": classify_direction(
                first_change, second_change
            ),
            "XGBoost_Prediction": xgb_prediction,
            "Persistence_Prediction": persistence_prediction,
            "XGBoost_Absolute_Error": abs(
                target_value - xgb_prediction
            ),
            "Persistence_Absolute_Error": abs(
                target_value - persistence_prediction
            ),
            "XGBoost_Bias": target_value - xgb_prediction,
            "Persistence_Bias": target_value - persistence_prediction,
        })

    if missing_intermediate:
        raise ValueError(
            f"{len(missing_intermediate)} rows did not have exactly "
            "two future observations ending at Target_Date. "
            "Inspect these rows before drawing conclusions. "
            f"First row indices: {missing_intermediate[:10]}"
        )

    details = pd.DataFrame(records)

    # Summary by direction pattern.
    direction_summary = (
        details.groupby("Direction_Pattern")
        .agg(
            Samples=("Target_Value", "size"),
            Mean_First_Change=(
                "Origin_to_Intermediate_Change", "mean"
            ),
            Mean_Second_Change=(
                "Intermediate_to_Target_Change", "mean"
            ),
            Mean_Absolute_First_Change=(
                "First_Change_Absolute", "mean"
            ),
            XGBoost_MAE=("XGBoost_Absolute_Error", "mean"),
            Persistence_MAE=("Persistence_Absolute_Error", "mean"),
            XGBoost_Bias=("XGBoost_Bias", "mean"),
            Persistence_Bias=("Persistence_Bias", "mean"),
        )
        .reset_index()
    )

    direction_summary["XGBoost_Improvement_Percent"] = (
        (
            direction_summary["Persistence_MAE"]
            - direction_summary["XGBoost_MAE"]
        )
        / direction_summary["Persistence_MAE"].replace(0, np.nan)
        * 100
    )

    direction_summary["XGBoost_Win_Rate_Percent"] = (
        details.groupby("Direction_Pattern")
        .apply(
            lambda g: (
                g["XGBoost_Absolute_Error"]
                < g["Persistence_Absolute_Error"]
            ).mean() * 100,
            include_groups=False,
        )
        .values
    )

    # Summary by magnitude of the first measurement change.
    details["First_Change_Group"] = pd.cut(
        details["First_Change_Absolute"],
        bins=[-0.001, 1, 3, 5, np.inf],
        labels=["<=1", "1-3", "3-5", ">5"],
    )

    magnitude_summary = (
        details.groupby("First_Change_Group", observed=False)
        .agg(
            Samples=("Target_Value", "size"),
            XGBoost_MAE=("XGBoost_Absolute_Error", "mean"),
            Persistence_MAE=("Persistence_Absolute_Error", "mean"),
            Mean_Second_Change=(
                "Intermediate_to_Target_Change", "mean"
            ),
        )
        .reset_index()
    )

    magnitude_summary["XGBoost_Improvement_Percent"] = (
        (
            magnitude_summary["Persistence_MAE"]
            - magnitude_summary["XGBoost_MAE"]
        )
        / magnitude_summary["Persistence_MAE"].replace(0, np.nan)
        * 100
    )

    detail_path = (
        REPORT_DIR / "h2_intermediate_change_diagnostics_v3.csv"
    )
    direction_path = (
        REPORT_DIR / "h2_direction_pattern_summary_v3.csv"
    )
    magnitude_path = (
        REPORT_DIR / "h2_first_change_magnitude_summary_v3.csv"
    )

    details.to_csv(detail_path, index=False)
    direction_summary.to_csv(direction_path, index=False)
    magnitude_summary.to_csv(magnitude_path, index=False)

    print("=" * 75)
    print("H2 VALIDATION - INTERMEDIATE CHANGE DIAGNOSTICS")
    print("=" * 75)

    print(f"Validation predictions analyzed: {len(details)}")
    print("\nDIRECTION PATTERN SUMMARY")
    print(direction_summary.round(3).to_string(index=False))

    print("\nFIRST CHANGE MAGNITUDE SUMMARY")
    print(magnitude_summary.round(3).to_string(index=False))

    print("\nREPORTS SAVED")
    print(detail_path.relative_to(ROOT))
    print(direction_path.relative_to(ROOT))
    print(magnitude_path.relative_to(ROOT))


if __name__ == "__main__":
    main()
