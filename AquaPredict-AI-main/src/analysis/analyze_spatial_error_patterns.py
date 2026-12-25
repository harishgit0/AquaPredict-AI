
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
        pred_dates = pd.to_datetime(predictions[column])
        source_dates = pd.to_datetime(source[column])

        if not pred_dates.reset_index(drop=True).equals(
            source_dates.reset_index(drop=True)
        ):
            raise ValueError(f"{column} mismatch.")

    if not (
        (predictions["Actual"].reset_index(drop=True)
         - source["Target_Water_Level"].reset_index(drop=True))
        .abs().lt(1e-8).all()
    ):
        raise ValueError("Actual target values do not match.")

    df = predictions.copy()

    for column in ["Latitude", "Longitude", "Block"]:
        df[column] = source[column].to_numpy()

    df["Target_Change"] = (
        df["Actual"] - source["Water_Level_Lag_1"].to_numpy()
    )

    df["Absolute_Error"] = (
        df["XGBoost_Prediction"] - df["Actual"]
    ).abs()

    df["Difficult"] = (
        (df["Actual"] > 30) &
        (df["Target_Change"] > 5)
    )

    print("\n" + "=" * 65)
    print(f"HORIZON {horizon} - SPATIAL ERROR ANALYSIS")
    print("=" * 65)

    print(f"Total observations: {len(df)}")
    print(f"Difficult observations: {df['Difficult'].sum()}")
    print(
        f"Overall difficult rate: "
        f"{df['Difficult'].mean() * 100:.2f}%"
    )

    # Block-level analysis
    block_summary = (
        df.groupby("Block")
        .agg(
            Samples=("Difficult", "size"),
            Difficult=("Difficult", "sum"),
            Mean_Absolute_Error=("Absolute_Error", "mean")
        )
        .reset_index()
    )

    block_summary["Difficult_Rate_Pct"] = (
        block_summary["Difficult"] /
        block_summary["Samples"] * 100
    )

    block_summary = block_summary[
        block_summary["Samples"] >= 20
    ].sort_values("Difficult_Rate_Pct", ascending=False)

    print("\nBLOCKS WITH AT LEAST 20 OBSERVATIONS")
    print(
        block_summary.round(2).to_string(index=False)
    )

    # Approximate geographic grid analysis
    df["Latitude_Grid"] = (df["Latitude"] / 0.1).round() * 0.1
    df["Longitude_Grid"] = (df["Longitude"] / 0.1).round() * 0.1

    grid_summary = (
        df.groupby(["Latitude_Grid", "Longitude_Grid"])
        .agg(
            Samples=("Difficult", "size"),
            Difficult=("Difficult", "sum")
        )
        .reset_index()
    )

    grid_summary["Difficult_Rate_Pct"] = (
        grid_summary["Difficult"] /
        grid_summary["Samples"] * 100
    )

    grid_summary = grid_summary[
        grid_summary["Samples"] >= 10
    ].sort_values(
        ["Difficult_Rate_Pct", "Difficult"],
        ascending=False
    )

    print("\nTOP 5 GEOGRAPHIC GRID CELLS")
    if grid_summary.empty:
        print("No grid cells meet the minimum sample requirement.")
    else:
        print(grid_summary.head(5).round(2).to_string(index=False))

print("\nSPATIAL ERROR ANALYSIS COMPLETED")
