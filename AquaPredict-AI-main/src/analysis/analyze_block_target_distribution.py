
import pandas as pd
from pathlib import Path

SPLIT_DIR = Path("data/processed/splits")

for horizon in [1, 2]:

    train = pd.read_csv(
        SPLIT_DIR / f"horizon_{horizon}_train.csv"
    )

    validation = pd.read_csv(
        SPLIT_DIR / f"horizon_{horizon}_validation.csv"
    )

    print("\n" + "=" * 70)
    print(f"HORIZON {horizon} - BLOCK TARGET DISTRIBUTION")
    print("=" * 70)

    for name, df in [
        ("TRAIN", train),
        ("VALIDATION", validation)
    ]:

        summary = (
            df.groupby("Block")
            .agg(
                Samples=("Target_Water_Level", "size"),
                Mean=("Target_Water_Level", "mean"),
                Median=("Target_Water_Level", "median"),
                Std=("Target_Water_Level", "std"),
                Above_30=(
                    "Target_Water_Level",
                    lambda x: (x > 30).sum()
                )
            )
            .reset_index()
        )

        summary["Above_30_Pct"] = (
            summary["Above_30"] / summary["Samples"] * 100
        )

        summary = summary[
            summary["Samples"] >= 30
        ].sort_values("Mean", ascending=False)

        print(f"\n{name}")
        print("-" * 60)
        print(summary.round(2).to_string(index=False))

print("\nBLOCK TARGET DISTRIBUTION ANALYSIS COMPLETED")
