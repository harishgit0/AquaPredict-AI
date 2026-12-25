
import pandas as pd
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

PRED_DIR = PROJECT_ROOT / "data" / "processed" / "predictions_v3"
SPLIT_DIR = PROJECT_ROOT / "data" / "processed" / "splits_v3"

MINIMUM_SAMPLES = 30

for horizon in [1, 2]:

    pred_file = (
        PRED_DIR / f"xgboost_horizon_{horizon}_validation_v3.csv"
    )

    split_file = (
        SPLIT_DIR / f"horizon_{horizon}_validation.csv"
    )

    pred = pd.read_csv(pred_file)
    source = pd.read_csv(split_file)

    if len(pred) != len(source):
        raise ValueError(
            f"H{horizon}: Prediction and validation row counts differ."
        )

    # Verify that predictions correspond to the correct observations.
    for col in ["Origin_Date", "Target_Date"]:
        pred_dates = pd.to_datetime(pred[col]).reset_index(drop=True)
        source_dates = pd.to_datetime(source[col]).reset_index(drop=True)

        if not pred_dates.equals(source_dates):
            raise ValueError(f"H{horizon}: {col} mismatch.")

    # Verify canonical block labels.
    if "Block" not in pred.columns:
        raise ValueError("Block column missing from prediction file.")

    pred_blocks = pred["Block"].fillna("").astype(str).reset_index(drop=True)
    source_blocks = source["Block"].fillna("").astype(str).reset_index(drop=True)

    if not pred_blocks.equals(source_blocks):
        raise ValueError(f"H{horizon}: Block labels do not match.")

    df = pred.copy()

    df["Absolute_Error"] = (
        df["XGBoost_Prediction"] - df["Actual"]
    ).abs()

    df["Signed_Error"] = (
        df["XGBoost_Prediction"] - df["Actual"]
    )

    summary = (
        df.groupby("Block")
        .agg(
            Samples=("Actual", "size"),
            MAE=("Absolute_Error", "mean"),
            RMSE=(
                "Signed_Error",
                lambda x: (x.pow(2).mean()) ** 0.5
            ),
            Mean_Bias=("Signed_Error", "mean"),
            Mean_Actual=("Actual", "mean")
        )
        .reset_index()
    )

    summary = (
        summary[summary["Samples"] >= MINIMUM_SAMPLES]
        .sort_values("MAE", ascending=False)
    )

    print("\n" + "=" * 65)
    print(f"HORIZON {horizon} - V3 CANONICAL BLOCK PERFORMANCE")
    print("=" * 65)

    print(
        summary.round(2).to_string(index=False)
    )

print("\nV3 BLOCK PERFORMANCE ANALYSIS COMPLETED")
