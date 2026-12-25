
import pandas as pd
from pathlib import Path

PREDICTION_DIR = Path("data/processed/predictions")

for horizon in [1, 2]:

    path = PREDICTION_DIR / f"xgboost_horizon_{horizon}_validation.csv"

    df = pd.read_csv(path)

    print("\n" + "=" * 75)
    print(f"HORIZON {horizon} - VALIDATION ERROR ANALYSIS")
    print("=" * 75)

    required_columns = [
        "Actual",
        "Persistence_Prediction",
        "XGBoost_Prediction"
    ]

    missing = [c for c in required_columns if c not in df.columns]

    if missing:
        raise ValueError(f"Missing columns: {missing}")

    for col in required_columns:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df.dropna(subset=required_columns).copy()

    # Calculate prediction errors
    df["XGBoost_Error"] = (
        df["XGBoost_Prediction"] - df["Actual"]
    )

    df["Persistence_Error"] = (
        df["Persistence_Prediction"] - df["Actual"]
    )

    df["XGBoost_Absolute_Error"] = df["XGBoost_Error"].abs()
    df["Persistence_Absolute_Error"] = df["Persistence_Error"].abs()

    print(f"\nValid samples: {len(df)}")

    print("\n1. MODEL COMPARISON")
    print("-" * 60)

    for name, col in [
        ("Persistence", "Persistence_Absolute_Error"),
        ("XGBoost", "XGBoost_Absolute_Error")
    ]:
        print(f"\n{name}:")
        print(f"MAE: {df[col].mean():.4f}")
        print(f"Median AE: {df[col].median():.4f}")
        print(f"90th percentile AE: {df[col].quantile(0.90):.4f}")
        print(f"Maximum AE: {df[col].max():.4f}")

    print("\n2. XGBOOST ERROR DIRECTION")
    print("-" * 60)

    errors = df["XGBoost_Error"]

    print(f"Mean bias: {errors.mean():.4f}")
    print(f"Overpredictions: {(errors > 0).sum()}")
    print(f"Underpredictions: {(errors < 0).sum()}")
    print(f"Exact predictions: {(errors == 0).sum()}")

    print("\n3. WHICH MODEL WON?")
    print("-" * 60)

    xgb_better = (
        df["XGBoost_Absolute_Error"]
        < df["Persistence_Absolute_Error"]
    ).sum()

    persistence_better = (
        df["Persistence_Absolute_Error"]
        < df["XGBoost_Absolute_Error"]
    ).sum()

    ties = (
        df["Persistence_Absolute_Error"]
        == df["XGBoost_Absolute_Error"]
    ).sum()

    print(f"XGBoost better: {xgb_better}")
    print(f"Persistence better: {persistence_better}")
    print(f"Ties: {ties}")

    print("\n4. LARGEST 10 XGBOOST ERRORS")
    print("-" * 60)

    display_cols = [
        c for c in [
            "Origin_Date",
            "Target_Date",
            "Actual",
            "Persistence_Prediction",
            "XGBoost_Prediction",
            "XGBoost_Error",
            "XGBoost_Absolute_Error"
        ]
        if c in df.columns
    ]

    print(
        df.nlargest(10, "XGBoost_Absolute_Error")[display_cols]
        .to_string(index=False)
    )

print("\nVALIDATION ERROR ANALYSIS COMPLETED")
