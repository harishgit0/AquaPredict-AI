
import pandas as pd
from pathlib import Path

SPLIT_DIR = Path("data/processed/splits")

for horizon in [1, 2]:

    print("\n" + "=" * 60)
    print(f"HORIZON {horizon} - HIGH VALUE TARGET JUMPS")
    print("=" * 60)

    for split in ["train", "validation"]:

        df = pd.read_csv(
            SPLIT_DIR / f"horizon_{horizon}_{split}.csv"
        )

        high = df[df["Target_Water_Level"] > 30].copy()

        if high.empty:
            continue

        high["Target_Change"] = (
            high["Target_Water_Level"]
            - high["Water_Level_Lag_1"]
        )

        change = high["Target_Change"]

        print(f"\n{split.upper()} | Samples: {len(high)}")
        print("-" * 45)
        print(f"Mean target change:   {change.mean():.2f}")
        print(f"Median target change: {change.median():.2f}")
        print(f"Mean absolute change: {change.abs().mean():.2f}")
        print(f"Largest increase:     {change.max():.2f}")
        print(f"Largest decrease:     {change.min():.2f}")
        print(f"Target higher:        {(change > 0).sum()}")
        print(f"Target lower:         {(change < 0).sum()}")
        print(f"No change:            {(change == 0).sum()}")

print("\nHIGH VALUE TARGET JUMP ANALYSIS COMPLETED")
