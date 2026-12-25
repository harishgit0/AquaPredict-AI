
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[2]

SPLIT_DIR = ROOT / "data" / "processed" / "splits_v3"
PREDICTION_DIR = ROOT / "data" / "processed" / "predictions_v3"
REPORT_DIR = ROOT / "reports"

REPORT_DIR.mkdir(parents=True, exist_ok=True)

SELECTED_WELLS = {
    "AJM_26.469764_74.415755_PZ": "AJMER RURAL",
    "AJM_26.748992_74.730448_DW": "SILORA",
    "AJM_26.715440_74.799890_DW": "SILORA",
}

HIGH_VALUE_THRESHOLD = 30
SUDDEN_INCREASE_THRESHOLD = 5
LONG_GAP_THRESHOLD = 200


def calculate_metrics(group, prediction_column):
    actual = group["Actual"].to_numpy()
    predicted = group[prediction_column].to_numpy()

    errors = actual - predicted

    return {
        "Samples": len(group),
        "MAE": np.mean(np.abs(errors)),
        "RMSE": np.sqrt(np.mean(errors ** 2)),
        "Mean_Bias": np.mean(errors),
        "Underpredictions": int((errors > 0).sum()),
        "Overpredictions": int((errors < 0).sum()),
        "Exact_Predictions": int((errors == 0).sum()),
    }


def load_horizon_data(horizon):
    split_path = SPLIT_DIR / f"horizon_{horizon}_validation.csv"
    prediction_path = (
        PREDICTION_DIR
        / f"xgboost_horizon_{horizon}_validation_v3.csv"
    )

    split = pd.read_csv(split_path)
    predictions = pd.read_csv(prediction_path)

    # Verify row-by-row correspondence before attaching well IDs.
    assert len(split) == len(predictions), (
        f"H{horizon}: Row count mismatch"
    )

    assert pd.to_datetime(split["Origin_Date"]).equals(
        pd.to_datetime(predictions["Origin_Date"])
    ), f"H{horizon}: Origin dates do not match"

    assert pd.to_datetime(split["Target_Date"]).equals(
        pd.to_datetime(predictions["Target_Date"])
    ), f"H{horizon}: Target dates do not match"

    assert split["Block"].equals(
        predictions["Block"]
    ), f"H{horizon}: Blocks do not match"

    assert np.allclose(
        split["Target_Water_Level"],
        predictions["Actual"],
        equal_nan=True,
    ), f"H{horizon}: Actual values do not match"

    # Attach well identity using the verified row alignment.
    data = predictions.copy()

    data["Provisional_Well_ID"] = (
        split["Provisional_Well_ID"].to_numpy()
    )

    data["Origin_Actual"] = (
        split["Water_Level_Lag_1"].to_numpy()
    )

    data["Gap_Before_Origin_Days"] = (
        split["Previous_Observation_Interval_Days"].to_numpy()
    )

    data["Horizon_Days"] = split["Horizon_Days"].to_numpy()

    data["Actual_Increase_From_Origin"] = (
        data["Actual"] - data["Origin_Actual"]
    )

    data["XGBoost_Error"] = (
        data["Actual"] - data["XGBoost_Prediction"]
    )

    data["Persistence_Error"] = (
        data["Actual"] - data["Persistence_Prediction"]
    )

    data["Horizon"] = f"H{horizon}"

    return data


def main():
    all_data = []

    for horizon in [1, 2]:
        data = load_horizon_data(horizon)

        selected = data[
            data["Provisional_Well_ID"].isin(SELECTED_WELLS)
        ].copy()

        all_data.append(selected)

    if not all_data:
        print("No data found.")
        return

    detailed = pd.concat(all_data, ignore_index=True)

    if detailed.empty:
        print("No selected wells found in validation predictions.")
        return

    detailed["Well_Block"] = detailed[
        "Provisional_Well_ID"
    ].map(SELECTED_WELLS)

    detailed["Target_Date"] = pd.to_datetime(
        detailed["Target_Date"]
    )

    detailed["Origin_Date"] = pd.to_datetime(
        detailed["Origin_Date"]
    )

    detailed = detailed.sort_values(
        ["Provisional_Well_ID", "Horizon", "Target_Date"]
    )

    # Define the diagnostic groups.
    conditions = {
        "ALL": pd.Series(True, index=detailed.index),

        "HIGH_TARGET_GE_30": (
            detailed["Actual"] >= HIGH_VALUE_THRESHOLD
        ),

        "SUDDEN_INCREASE_GT_5": (
            detailed["Actual_Increase_From_Origin"]
            > SUDDEN_INCREASE_THRESHOLD
        ),

        "LONG_PREVIOUS_GAP_GT_200_DAYS": (
            detailed["Gap_Before_Origin_Days"]
            > LONG_GAP_THRESHOLD
        ),
    }

    summary_rows = []

    for well_id, block in SELECTED_WELLS.items():
        for horizon in ["H1", "H2"]:
            well_data = detailed[
                (detailed["Provisional_Well_ID"] == well_id)
                & (detailed["Horizon"] == horizon)
            ]

            for segment, condition in conditions.items():
                group = well_data[condition.loc[well_data.index]]

                if group.empty:
                    continue

                xgb_metrics = calculate_metrics(
                    group, "XGBoost_Prediction"
                )

                persistence_metrics = calculate_metrics(
                    group, "Persistence_Prediction"
                )

                row = {
                    "Well_ID": well_id,
                    "Block": block,
                    "Horizon": horizon,
                    "Segment": segment,
                    "XGBoost_MAE": xgb_metrics["MAE"],
                    "XGBoost_RMSE": xgb_metrics["RMSE"],
                    "XGBoost_Mean_Bias": xgb_metrics["Mean_Bias"],
                    "XGBoost_Underpredictions": (
                        xgb_metrics["Underpredictions"]
                    ),
                    "XGBoost_Overpredictions": (
                        xgb_metrics["Overpredictions"]
                    ),
                    "Persistence_MAE": persistence_metrics["MAE"],
                    "Persistence_RMSE": persistence_metrics["RMSE"],
                    "Persistence_Mean_Bias": (
                        persistence_metrics["Mean_Bias"]
                    ),
                    "Persistence_Underpredictions": (
                        persistence_metrics["Underpredictions"]
                    ),
                    "Persistence_Overpredictions": (
                        persistence_metrics["Overpredictions"]
                    ),
                    "XGBoost_Better_Samples": int(
                        (
                            np.abs(group["XGBoost_Error"])
                            < np.abs(group["Persistence_Error"])
                        ).sum()
                    ),
                    "Persistence_Better_Samples": int(
                        (
                            np.abs(group["Persistence_Error"])
                            < np.abs(group["XGBoost_Error"])
                        ).sum()
                    ),
                    "Tied_Samples": int(
                        (
                            np.abs(group["Persistence_Error"])
                            == np.abs(group["XGBoost_Error"])
                        ).sum()
                    ),
                }

                row["Samples"] = len(group)

                summary_rows.append(row)

    summary = pd.DataFrame(summary_rows)

    detail_path = (
        REPORT_DIR / "selected_well_prediction_errors_v3.csv"
    )

    summary_path = (
        REPORT_DIR / "selected_well_prediction_error_summary_v3.csv"
    )

    detailed.to_csv(detail_path, index=False)
    summary.to_csv(summary_path, index=False)

    print("\n" + "=" * 72)
    print("SELECTED WELL VALIDATION ERROR ANALYSIS")
    print("=" * 72)

    print(f"\nDetailed prediction rows: {len(detailed)}")
    print(f"Summary groups: {len(summary)}")

    print("\nWELL COVERAGE")
    print("-" * 72)

    coverage = (
        detailed.groupby(
            ["Provisional_Well_ID", "Well_Block", "Horizon"]
        )
        .agg(
            Validation_Samples=("Actual", "size"),
            High_Target_Samples=(
                "Actual",
                lambda x: int((x >= HIGH_VALUE_THRESHOLD).sum()),
            ),
            Sudden_Increase_Samples=(
                "Actual_Increase_From_Origin",
                lambda x: int(
                    (x > SUDDEN_INCREASE_THRESHOLD).sum()
                ),
            ),
            Long_Previous_Gap_Samples=(
                "Gap_Before_Origin_Days",
                lambda x: int((x > LONG_GAP_THRESHOLD).sum()),
            ),
        )
        .reset_index()
    )

    print(coverage.to_string(index=False))

    print("\nERROR SUMMARY")
    print("-" * 72)

    display_columns = [
        "Well_ID",
        "Horizon",
        "Segment",
        "Samples",
        "XGBoost_MAE",
        "Persistence_MAE",
        "XGBoost_Mean_Bias",
        "XGBoost_Better_Samples",
        "Persistence_Better_Samples",
    ]

    print(
        summary[display_columns].round(3).to_string(index=False)
    )

    print("\nFILES SAVED")
    print(detail_path.relative_to(ROOT))
    print(summary_path.relative_to(ROOT))


if __name__ == "__main__":
    main()
