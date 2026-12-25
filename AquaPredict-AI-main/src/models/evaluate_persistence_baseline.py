
from pathlib import Path

import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]

SPLIT_DIR = PROJECT_ROOT / "data" / "processed" / "splits"
REPORT_DIR = PROJECT_ROOT / "reports"

REPORT_DIR.mkdir(parents=True, exist_ok=True)

OUTPUT_REPORT = REPORT_DIR / "persistence_baseline_report.txt"


def calculate_metrics(actual, predicted):
    """Calculate regression metrics without scikit-learn."""

    actual = np.asarray(actual, dtype=float)
    predicted = np.asarray(predicted, dtype=float)

    errors = actual - predicted

    mae = np.mean(np.abs(errors))
    rmse = np.sqrt(np.mean(errors ** 2))

    total_variance = np.sum((actual - np.mean(actual)) ** 2)

    if total_variance == 0:
        r2 = np.nan
    else:
        residual_variance = np.sum(errors ** 2)
        r2 = 1 - (residual_variance / total_variance)

    return mae, rmse, r2


def evaluate_split(horizon, split_name):
    filename = f"horizon_{horizon}_{split_name}.csv"
    filepath = SPLIT_DIR / filename

    if not filepath.exists():
        raise FileNotFoundError(f"Missing split file: {filepath}")

    df = pd.read_csv(filepath)

    required_columns = [
        "Water_Level_Lag_1",
        "Target_Water_Level",
        "Origin_Date",
        "Target_Date",
    ]

    missing_columns = [
        col for col in required_columns if col not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"{filename} is missing columns: {missing_columns}"
        )

    # Persistence prediction: use the last observed water level.
    if df["Water_Level_Lag_1"].isna().any():
        raise ValueError(
            f"{filename} contains missing Water_Level_Lag_1 values."
        )

    if df["Target_Water_Level"].isna().any():
        raise ValueError(
            f"{filename} contains missing target values."
        )

    actual = df["Target_Water_Level"]
    predicted = df["Water_Level_Lag_1"]

    mae, rmse, r2 = calculate_metrics(actual, predicted)

    return {
        "Horizon": horizon,
        "Split": split_name.capitalize(),
        "Samples": len(df),
        "MAE": mae,
        "RMSE": rmse,
        "R2": r2,
        "Origin_Start": df["Origin_Date"].min(),
        "Target_End": df["Target_Date"].max(),
    }


def main():
    print("\nAQUAPREDICT AI - PERSISTENCE BASELINE")
    print("=" * 65)

    results = []

    for horizon in [1, 2]:
        print(f"\nHORIZON {horizon}")
        print("-" * 65)

        for split_name in ["validation", "test"]:
            result = evaluate_split(horizon, split_name)
            results.append(result)

            print(
                f"{result['Split']:12} | "
                f"Samples: {result['Samples']:5} | "
                f"MAE: {result['MAE']:.4f} | "
                f"RMSE: {result['RMSE']:.4f} | "
                f"R2: {result['R2']:.4f}"
            )

    results_df = pd.DataFrame(results)

    with open(OUTPUT_REPORT, "w", encoding="utf-8") as file:
        file.write("AQUAPREDICT AI - PERSISTENCE BASELINE REPORT\n")
        file.write("=" * 65 + "\n\n")

        file.write(
            "Prediction rule: Target prediction = Water_Level_Lag_1\n"
        )
        file.write(
            "Metrics: MAE, RMSE, R2\n"
        )
        file.write(
            "Note: Water Level measurement unit has not yet been confirmed.\n\n"
        )

        file.write(results_df.to_string(index=False))
        file.write("\n")

    print("\n" + "=" * 65)
    print("BASELINE EVALUATION COMPLETED")
    print(f"Report saved: {OUTPUT_REPORT}")


if __name__ == "__main__":
    main()
