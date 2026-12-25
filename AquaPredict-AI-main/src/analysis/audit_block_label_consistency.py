
import pandas as pd
from pathlib import Path

SPLIT_DIR = Path("data/processed/splits")

for horizon in [1, 2]:

    print("\n" + "=" * 65)
    print(f"HORIZON {horizon} - BLOCK LABEL AUDIT")
    print("=" * 65)

    for split in ["train", "validation", "test"]:

        path = SPLIT_DIR / f"horizon_{horizon}_{split}.csv"
        df = pd.read_csv(path)

        counts = (
            df["Block"]
            .fillna("MISSING")
            .astype(str)
            .str.strip()
            .value_counts()
        )

        print(f"\n{split.upper()} - {len(df)} samples")
        print("-" * 45)

        for block, count in counts.items():
            print(f"{block:<25} {count:>6}")

print("\nBLOCK LABEL AUDIT COMPLETED")
