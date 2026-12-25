
import pandas as pd
from pathlib import Path

SPLIT_DIR = Path("data/processed/splits")

for horizon in [1, 2]:

    print("\n" + "=" * 65)
    print(f"HORIZON {horizon} - HIGH VALUE TREND ANALYSIS")
    print("=" * 65)

    for split in ["train", "validation"]:

        df = pd.read_csv(
            SPLIT_DIR / f"horizon_{horizon}_{split}.csv"
        )

        high = df[df["Target_Water_Level"] > 30].copy()

        print(f"\n{split.upper()}")
        print("-" * 45)
        print(f"High-value samples: {len(high)}")

        if high.empty:
            continue

        # Change from latest observation to previous observation
        high["Recent_Change"] = (
            high["Water_Level_Lag_1"]
            - high["Water_Level_Lag_2"]
        )

        # Change from older observation to latest observation
        high["Recent_Change_2"] = (
            high["Water_Level_Lag_2"]
            - high["Water_Level_Lag_3"]
        )

        for column in [
            "Water_Level_Lag_1",
            "Water_Level_Lag_2",
            "Water_Level_Lag_3",
            "Recent_Change",
            "Recent_Change_2"
        ]:
            print(
                f"{column}: "
                f"mean={high[column].mean():.2f}, "
                f"median={high[column].median():.2f}, "
                f"missing={high[column].isna().sum()}"
            )

        rising = (high["Recent_Change"] > 0).sum()
        falling = (high["Recent_Change"] < 0).sum()

        print(f"Rising before target: {rising}")
        print(f"Falling before target: {falling}")

print("\nHIGH VALUE TREND ANALYSIS COMPLETED")
