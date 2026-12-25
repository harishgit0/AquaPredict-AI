
import pandas as pd
from pathlib import Path

SPLIT_DIR = Path("data/processed/splits")
PREDICTION_DIR = Path("data/processed/predictions")

for horizon in [1, 2]:

    print("\n" + "=" * 75)
    print(f"HORIZON {horizon} - TARGET DISTRIBUTION ANALYSIS")
    print("=" * 75)

    train_path = SPLIT_DIR / f"horizon_{horizon}_train.csv"
    val_path = SPLIT_DIR / f"horizon_{horizon}_validation.csv"
    pred_path = PREDICTION_DIR / f"xgboost_horizon_{horizon}_validation.csv"

    train = pd.read_csv(train_path)
    validation = pd.read_csv(val_path)
    predictions = pd.read_csv(pred_path)

    # Training and validation target distributions
    print("\n1. TRAINING VS VALIDATION TARGET DISTRIBUTION")
    print("-" * 65)

    for name, series in [
        ("Training", train["Target_Water_Level"]),
        ("Validation", validation["Target_Water_Level"])
    ]:
        print(f"\n{name}:")
        print(f"Samples: {series.count()}")
        print(f"Mean: {series.mean():.4f}")
        print(f"Median: {series.median():.4f}")
        print(f"Std: {series.std():.4f}")
        print(f"Minimum: {series.min():.4f}")
        print(f"Maximum: {series.max():.4f}")
        print(f"25th percentile: {series.quantile(0.25):.4f}")
        print(f"75th percentile: {series.quantile(0.75):.4f}")
        print(f"90th percentile: {series.quantile(0.90):.4f}")

    # Prediction distribution
    print("\n2. VALIDATION ACTUAL VS PREDICTION DISTRIBUTION")
    print("-" * 65)

    for col in [
        "Actual",
        "Persistence_Prediction",
        "XGBoost_Prediction"
    ]:
        print(f"\n{col}:")
        print(f"Mean: {predictions[col].mean():.4f}")
        print(f"Median: {predictions[col].median():.4f}")
        print(f"Std: {predictions[col].std():.4f}")
        print(f"Minimum: {predictions[col].min():.4f}")
        print(f"Maximum: {predictions[col].max():.4f}")

    # Error by actual target-value range
    print("\n3. XGBOOST ERROR BY ACTUAL VALUE RANGE")
    print("-" * 65)

    predictions["Error"] = (
        predictions["XGBoost_Prediction"] - predictions["Actual"]
    )

    predictions["Absolute_Error"] = predictions["Error"].abs()

    predictions["Actual_Range"] = pd.cut(
        predictions["Actual"],
        bins=[-float("inf"), 10, 20, 30, 40, 50, 60, float("inf")],
        labels=[
            "Below 10",
            "10 to 20",
            "20 to 30",
            "30 to 40",
            "40 to 50",
            "50 to 60",
            "Above 60"
        ]
    )

    grouped = predictions.groupby(
        "Actual_Range",
        observed=False
    ).agg(
        Samples=("Actual", "count"),
        Mean_Actual=("Actual", "mean"),
        Mean_Prediction=("XGBoost_Prediction", "mean"),
        Mean_Bias=("Error", "mean"),
        MAE=("Absolute_Error", "mean")
    )

    print(grouped.round(4).to_string())

    # Error by target year
    print("\n4. XGBOOST ERROR BY TARGET YEAR")
    print("-" * 65)

    predictions["Target_Date"] = pd.to_datetime(
        predictions["Target_Date"]
    )

    predictions["Target_Year"] = predictions["Target_Date"].dt.year

    yearly = predictions.groupby("Target_Year").agg(
        Samples=("Actual", "count"),
        Mean_Actual=("Actual", "mean"),
        Mean_Prediction=("XGBoost_Prediction", "mean"),
        Mean_Bias=("Error", "mean"),
        MAE=("Absolute_Error", "mean")
    )

    print(yearly.round(4).to_string())

print("\nTARGET DISTRIBUTION ANALYSIS COMPLETED")
