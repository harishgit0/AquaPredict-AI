
import pandas as pd
from pathlib import Path

DATA_PATH = Path("data/processed/ajmer_monthly_curated_v2.csv")

df = pd.read_csv(DATA_PATH)

variants = [
    ["BHINAI", "BHINAY"],
    ["MASOODA", "MASUDA"],
    ["PISANGAN", "PEESANGAN"]
]

required = ["Block", "Village", "Latitude", "Longitude"]

missing = [col for col in required if col not in df.columns]

if missing:
    raise ValueError(f"Missing required columns: {missing}")

df["Block"] = df["Block"].astype(str).str.strip().str.upper()

for pair in variants:

    print("\n" + "=" * 65)
    print(f"COMPARING: {pair[0]} vs {pair[1]}")
    print("=" * 65)

    for block in pair:

        subset = df[df["Block"] == block].copy()

        print(f"\nBLOCK: {block}")
        print(f"Records: {len(subset)}")
        print(
            "Unique coordinates:",
            subset[["Latitude", "Longitude"]].drop_duplicates().shape[0]
        )

        villages = (
            subset.groupby("Village")
            .agg(
                Records=("Village", "size"),
                Unique_Locations=("Latitude", "nunique")
            )
            .sort_values("Records", ascending=False)
            .head(10)
        )

        print(villages.to_string())

        print("\nSample coordinates:")
        print(
            subset[["Village", "Latitude", "Longitude"]]
            .drop_duplicates()
            .head(8)
            .to_string(index=False)
        )

print("\nBLOCK NAME VARIANT INSPECTION COMPLETED")
