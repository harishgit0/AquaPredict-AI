
import pandas as pd
from pathlib import Path

SPLIT_DIR = Path("data/processed/splits")

THRESHOLDS = [10, 20, 30, 40, 50, 60]

for horizon in [1, 2]:

    print("\n" + "=" * 70)
    print(f"HORIZON {horizon} - HIGH TARGET VALUE COVERAGE")
    print("=" * 70)

    train = pd.read_csv(
        SPLIT_DIR / f"horizon_{horizon}_train.csv"
    )

    validation = pd.read_csv(
        SPLIT_DIR / f"horizon_{horizon}_validation.csv"
    )

    for name, df in [
        ("TRAINING", train),
        ("VALIDATION", validation)
    ]:

        target = df["Target_Water_Level"].dropna()

        print(f"\n{name}")
        print("-" * 50)
        print(f"Total samples: {len(target)}")

        for threshold in THRESHOLDS:

            count = (target > threshold).sum()
            percentage = count / len(target) * 100

            print(
                f"Above {threshold:2}: "
                f"{count:5} samples ({percentage:.2f}%)"
            )

        print(f"Maximum target: {target.max():.4f}")

print("\nHIGH-VALUE COVERAGE ANALYSIS COMPLETED")
