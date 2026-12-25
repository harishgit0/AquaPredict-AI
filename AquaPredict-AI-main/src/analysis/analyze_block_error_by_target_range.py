
import pandas as pd
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

PRED_DIR = PROJECT_ROOT / "data" / "processed" / "predictions_v3"
REPORT_DIR = PROJECT_ROOT / "reports"

REPORT_DIR.mkdir(parents=True, exist_ok=True)

MINIMUM_SAMPLES = 10

all_data = []

for horizon in [1, 2]:

    file_path = (
        PRED_DIR /
        f"xgboost_horizon_{horizon}_validation_v3.csv"
    )

    df = pd.read_csv(file_path)

    required = [
        "Block",
        "Actual",
        "XGBoost_Prediction"
    ]

    missing = [col for col in required if col not in df.columns]

    if missing:
        raise ValueError(
            f"H{horizon}: Missing columns: {missing}"
        )

    df["Horizon"] = f"H{horizon}"

    df["Signed_Error"] = (
        df["XGBoost_Prediction"] - df["Actual"]
    )

    df["Absolute_Error"] = df["Signed_Error"].abs()

    df["Target_Range"] = pd.cut(
        df["Actual"],
        bins=[-float("inf"), 10, 20, 30, float("inf")],
        labels=["Below 10", "10-20", "20-30", "30 and above"],
        right=False
    )

    all_data.append(df)

combined = pd.concat(all_data, ignore_index=True)

# Overall performance by horizon and actual target range.
range_summary = (
    combined.groupby(
        ["Horizon", "Target_Range"],
        observed=False
    )
    .agg(
        Samples=("Actual", "size"),
        MAE=("Absolute_Error", "mean"),
        RMSE=(
            "Signed_Error",
            lambda x: (x.pow(2).mean()) ** 0.5
        ),
        Mean_Bias=("Signed_Error", "mean")
    )
    .reset_index()
)

# Block-level performance within each target range.
block_summary = (
    combined.groupby(
        ["Horizon", "Block", "Target_Range"],
        observed=False
    )
    .agg(
        Samples=("Actual", "size"),
        MAE=("Absolute_Error", "mean"),
        RMSE=(
            "Signed_Error",
            lambda x: (x.pow(2).mean()) ** 0.5
        ),
        Mean_Bias=("Signed_Error", "mean")
    )
    .reset_index()
)

block_summary = block_summary[
    block_summary["Samples"] >= MINIMUM_SAMPLES
].sort_values(
    ["Horizon", "Target_Range", "MAE"],
    ascending=[True, True, False]
)

# Save detailed results.
output_file = REPORT_DIR / "block_error_by_target_range_v3.csv"

block_summary.to_csv(output_file, index=False)

print("\n" + "=" * 65)
print("OVERALL ERROR BY ACTUAL WATER LEVEL RANGE")
print("=" * 65)

print(range_summary.round(2).to_string(index=False))

print("\n" + "=" * 65)
print("HIGHEST-ERROR BLOCKS WITHIN EACH TARGET RANGE")
print("=" * 65)

for horizon in ["H1", "H2"]:

    print(f"\n{horizon}")

    subset = block_summary[
        block_summary["Horizon"] == horizon
    ]

    for target_range in [
        "Below 10",
        "10-20",
        "20-30",
        "30 and above"
    ]:

        group = subset[
            subset["Target_Range"] == target_range
        ].head(3)

        print(f"\nTarget range: {target_range}")

        if group.empty:
            print("Insufficient samples.")
        else:
            print(
                group[
                    ["Block", "Samples", "MAE", "Mean_Bias"]
                ].round(2).to_string(index=False)
            )

print(f"\nDetailed results saved to: {output_file}")
print("\nBLOCK ERROR BY TARGET RANGE ANALYSIS COMPLETED")
