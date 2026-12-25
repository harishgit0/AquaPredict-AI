
import pandas as pd
from pathlib import Path

SPLIT_DIR = Path("data/processed/splits")

for horizon in [1, 2]:

    print("\n" + "=" * 60)
    print(f"HORIZON {horizon} - HIGH VALUE SUMMARY")
    print("=" * 60)

    for split in ["train", "validation"]:

        df = pd.read_csv(
            SPLIT_DIR / f"horizon_{horizon}_{split}.csv"
        )

        high = df[df["Target_Water_Level"] > 30].copy()

        print(f"\n{split.upper()}")
        print("-" * 40)

        print(f"Samples above 30: {len(high)}")
        print(
            f"Unique wells: "
            f"{high['Provisional_Well_ID'].nunique()}"
        )

        if high.empty:
            continue

        print(
            f"Mean target: {high['Target_Water_Level'].mean():.2f}"
        )
        print(
            f"Maximum target: {high['Target_Water_Level'].max():.2f}"
        )

        summary = (
            high.groupby("Provisional_Well_ID")
            .agg(
                Samples=("Target_Water_Level", "size"),
                Maximum=("Target_Water_Level", "max")
            )
            .sort_values("Maximum", ascending=False)
            .head(5)
        )

        print("\nTop 5 wells:")
        print(summary.round(2).to_string())

print("\nCOMPACT ANALYSIS COMPLETED")
