
import pandas as pd
from pathlib import Path

PRED_DIR = Path("data/processed/predictions")
SPLIT_DIR = Path("data/processed/splits")

for horizon in [1, 2]:

    print("\n" + "=" * 60)
    print(f"HORIZON {horizon} - JUMP VS MODEL ERROR")
    print("=" * 60)

    predictions = pd.read_csv(
        PRED_DIR / f"xgboost_horizon_{horizon}_validation.csv"
    )

    source = pd.read_csv(
        SPLIT_DIR / f"horizon_{horizon}_validation.csv"
    )

    # Verify row counts before positional pairing.
    if len(predictions) != len(source):
        raise ValueError(
            f"Horizon {horizon}: row count mismatch. "
            f"Predictions={len(predictions)}, Source={len(source)}"
        )

    # Verify that both files contain the same observation sequence.
    for column in ["Origin_Date", "Target_Date"]:
        pred_dates = pd.to_datetime(predictions[column])
        source_dates = pd.to_datetime(source[column])

        if not pred_dates.reset_index(drop=True).equals(
            source_dates.reset_index(drop=True)
        ):
            raise ValueError(
                f"Horizon {horizon}: {column} sequence mismatch."
            )

    # Verify actual target values.
    if not (
        predictions["Actual"].reset_index(drop=True)
        .sub(source["Target_Water_Level"].reset_index(drop=True))
        .abs()
        .lt(1e-8)
        .all()
    ):
        raise ValueError(
            f"Horizon {horizon}: actual target values do not match."
        )

    # Add historical information using verified row order.
    df = predictions.copy()

    df["Provisional_Well_ID"] = source[
        "Provisional_Well_ID"
    ].to_numpy()

    df["Water_Level_Lag_1"] = source[
        "Water_Level_Lag_1"
    ].to_numpy()

    # Calculate target changes and prediction errors.
    df["Target_Change"] = (
        df["Actual"] - df["Water_Level_Lag_1"]
    )

    df["Signed_Error"] = (
        df["XGBoost_Prediction"] - df["Actual"]
    )

    df["Absolute_Error"] = df["Signed_Error"].abs()

    df["Underprediction"] = df["Signed_Error"] < 0

    high = df[df["Actual"] > 30]

    print(f"High-value validation samples: {len(high)}")

    groups = [
        ("All high-value samples", high),
        ("Target increased by > 5", high[high["Target_Change"] > 5]),
        ("Target increased by > 10", high[high["Target_Change"] > 10]),
        ("Target decreased", high[high["Target_Change"] < 0])
    ]

    for label, subset in groups:

        if subset.empty:
            print(f"\n{label}: No samples")
            continue

        print(f"\n{label}: n={len(subset)}")
        print(f"MAE: {subset['Absolute_Error'].mean():.2f}")
        print(f"Mean signed error: {subset['Signed_Error'].mean():.2f}")
        print(
            f"Underpredictions: "
            f"{subset['Underprediction'].sum()}"
        )

print("\nJUMP VS MODEL ERROR ANALYSIS COMPLETED")
