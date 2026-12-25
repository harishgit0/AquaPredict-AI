
import pandas as pd
from pathlib import Path

PATH = Path("data/processed/ajmer_monthly_curated_v3.csv")

df = pd.read_csv(PATH)

conflicts = (
    df.groupby(["Latitude", "Longitude"])["Block"]
    .nunique()
)

conflicts = conflicts[conflicts > 1]

print("CONFLICTING COORDINATES:", len(conflicts))

for latitude, longitude in conflicts.index:

    subset = df[
        (df["Latitude"] == latitude) &
        (df["Longitude"] == longitude)
    ]

    print("\n" + "=" * 55)
    print(f"COORDINATE: {latitude}, {longitude}")
    print("=" * 55)

    summary = (
        subset.groupby(["Block", "Block_Original", "Village"])
        .size()
        .reset_index(name="Records")
    )

    print(summary.to_string(index=False))

print("\nCOORDINATE CONFLICT INSPECTION COMPLETED")
