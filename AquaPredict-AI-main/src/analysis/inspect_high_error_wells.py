
import pandas as pd
from pathlib import Path

PRED_DIR = Path("data/processed/predictions")
SPLIT_DIR = Path("data/processed/splits")

for horizon in [1, 2]:

    predictions = pd.read_csv(
        PRED_DIR / f"xgboost_horizon_{horizon}_validation.csv"
    )

    source = pd.read_csv(
        SPLIT_DIR / f"horizon_{horizon}_validation.csv"
    )

    if len(predictions) != len(source):
        raise ValueError("Prediction and source row counts differ.")

    for column in ["Origin_Date", "Target_Date"]:
        if not (
            pd.to_datetime(predictions[column]).reset_index(drop=True)
            .equals(
                pd.to_datetime(source[column]).reset_index(drop=True)
            )
        ):
            raise ValueError(f"{column} mismatch.")

    df = predictions.copy()

    df["Provisional_Well_ID"] = source[
        "Provisional_Well_ID"
    ].to_numpy()

    df["Village"] = source["Village"].to_numpy()
    df["Block"] = source["Block"].to_numpy()

    df["Water_Level_Lag_1"] = source[
        "Water_Level_Lag_1"
    ].to_numpy()

    df["Target_Change"] = (
        df["Actual"] - df["Water_Level_Lag_1"]
    )

    df["Absolute_Error"] = (
        df["XGBoost_Prediction"] - df["Actual"]
    ).abs()

    # Focus on high-value observations with upward changes.
    difficult = df[
        (df["Actual"] > 30) &
        (df["Target_Change"] > 5)
    ]

    summary = (
        difficult.groupby(
            ["Provisional_Well_ID", "Village", "Block"]
        )
        .agg(
            Samples=("Actual", "size"),
            Mean_Error=("Absolute_Error", "mean"),
            Mean_Target_Change=("Target_Change", "mean"),
            Max_Actual=("Actual", "max")
        )
        .reset_index()
        .sort_values("Mean_Error", ascending=False)
    )

    print("\n" + "=" * 65)
    print(f"HORIZON {horizon} - DIFFICULT WELL ANALYSIS")
    print("=" * 65)

    print(f"Difficult samples: {len(difficult)}")
    print(f"Unique wells: {difficult['Provisional_Well_ID'].nunique()}")

    print("\nTOP 10 WELLS BY MEAN ABSOLUTE ERROR")

    if summary.empty:
        print("No matching observations.")
    else:
        print(
            summary.head(10).round(2).to_string(index=False)
        )

print("\nDIFFICULT WELL ANALYSIS COMPLETED")
