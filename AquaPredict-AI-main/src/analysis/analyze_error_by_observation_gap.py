
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[2]

SPLIT_DIR = ROOT / "data" / "processed" / "splits_v3"
PREDICTION_DIR = ROOT / "data" / "processed" / "predictions_v3"
REPORT_DIR = ROOT / "reports"

REPORT_DIR.mkdir(parents=True, exist_ok=True)

# Fixed observation-gap groups, in days.
GAP_BINS = [0, 180, 200, 250, 400, np.inf]
GAP_LABELS = [
    "<=180",
    "181-200",
    "201-250",
    "251-400",
    ">400",
]


def analyze_horizon(horizon):
    split_path = SPLIT_DIR / f"horizon_{horizon}_validation.csv"
    prediction_path = (
        PREDICTION_DIR
        / f"xgboost_horizon_{horizon}_validation_v3.csv"
    )

    split = pd.read_csv(split_path)
    predictions = pd.read_csv(prediction_path)

    if len(split) != len(predictions):
        raise ValueError(
            f"H{horizon}: Row count mismatch: "
            f"{len(split)} vs {len(predictions)}"
        )

    # Verify row-wise alignment before attaching observation intervals.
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
                f"H{horizon}: Alignment failed for "
                f"{split_col} and {pred_col}"
            )

    df = predictions.copy()

    df["Previous_Observation_Interval_Days"] = (
        split["Previous_Observation_Interval_Days"].values
    )

    df["XGBoost_Absolute_Error"] = (
        df["Actual"] - df["XGBoost_Prediction"]
    ).abs()

    df["Persistence_Absolute_Error"] = (
        df["Actual"] - df["Persistence_Prediction"]
    ).abs()

    # Positive bias means underprediction.
    df["XGBoost_Bias"] = (
        df["Actual"] - df["XGBoost_Prediction"]
    )

    df["Persistence_Bias"] = (
        df["Actual"] - df["Persistence_Prediction"]
    )

    df["Gap_Group"] = pd.cut(
        df["Previous_Observation_Interval_Days"],
        bins=GAP_BINS,
        labels=GAP_LABELS,
        include_lowest=True,
    )

    if df["Gap_Group"].isna().any():
        invalid = df[
            df["Gap_Group"].isna()
        ]["Previous_Observation_Interval_Days"]

        raise ValueError(
            f"H{horizon}: Invalid observation intervals found: "
            f"{invalid.isna().sum()} missing, "
            f"{(invalid < 0).sum()} negative"
        )

    df["Horizon"] = f"H{horizon}"

    summary = (
        df.groupby("Gap_Group", observed=False)
        .agg(
            Samples=("Actual", "size"),
            Mean_Gap_Days=(
                "Previous_Observation_Interval_Days", "mean"
            ),
            Median_Gap_Days=(
                "Previous_Observation_Interval_Days", "median"
            ),
            XGBoost_MAE=("XGBoost_Absolute_Error", "mean"),
            Persistence_MAE=("Persistence_Absolute_Error", "mean"),
            XGBoost_Bias=("XGBoost_Bias", "mean"),
            Persistence_Bias=("Persistence_Bias", "mean"),
        )
        .reset_index()
    )

    # Positive improvement means XGBoost has lower MAE.
    summary["XGBoost_Improvement_Percent"] = (
        (
            summary["Persistence_MAE"] - summary["XGBoost_MAE"]
        )
        / summary["Persistence_MAE"].replace(0, np.nan)
        * 100
    )

    summary["XGBoost_Win_Rate_Percent"] = (
        df.groupby("Gap_Group", observed=False)
        .apply(
            lambda group: (
                group["XGBoost_Absolute_Error"]
                < group["Persistence_Absolute_Error"]
            ).mean() * 100,
            include_groups=False,
        )
        .values
    )

    summary.insert(0, "Horizon", f"H{horizon}")

    print(f"\n{'=' * 65}")
    print(f"HORIZON {horizon} - ERROR BY PREVIOUS OBSERVATION GAP")
    print("=" * 65)

    print(
        summary.round(3).to_string(index=False)
    )

    return df, summary


def main():
    all_details = []
    all_summaries = []

    for horizon in [1, 2]:
        details, summary = analyze_horizon(horizon)
        all_details.append(details)
        all_summaries.append(summary)

    details_df = pd.concat(all_details, ignore_index=True)
    summary_df = pd.concat(all_summaries, ignore_index=True)

    detail_path = (
        REPORT_DIR / "observation_gap_prediction_errors_v3.csv"
    )
    summary_path = (
        REPORT_DIR / "observation_gap_error_summary_v3.csv"
    )

    details_df.to_csv(detail_path, index=False)
    summary_df.to_csv(summary_path, index=False)

    print("\n" + "=" * 65)
    print("ANALYSIS COMPLETED")
    print("=" * 65)
    print(f"Detailed results: {detail_path.relative_to(ROOT)}")
    print(f"Summary results:  {summary_path.relative_to(ROOT)}")
    print(f"Total validation predictions analyzed: {len(details_df)}")


if __name__ == "__main__":
    main()
