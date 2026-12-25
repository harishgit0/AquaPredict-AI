
import pandas as pd
from pathlib import Path

RAW = Path("data/raw/rajasthan_gw_manual_monthly_2011_2024.csv")
CURATED = Path("data/processed/ajmer_monthly_curated_v3.csv")

coordinates = [
    (26.0325752, 74.2154899),
    (26.605958, 74.705339)
]

raw = pd.read_csv(RAW, low_memory=False)
curated = pd.read_csv(CURATED)

for df in [raw, curated]:
    df["Latitude"] = pd.to_numeric(df["Latitude"], errors="coerce")
    df["Longitude"] = pd.to_numeric(df["Longitude"], errors="coerce")

for lat, lon in coordinates:

    print("\n" + "=" * 60)
    print(f"COORDINATE: {lat}, {lon}")
    print("=" * 60)

    for name, df in [("RAW", raw), ("CURATED", curated)]:

        subset = df[
            (df["Latitude"] - lat).abs() < 0.000001
        ]

        subset = subset[
            (subset["Longitude"] - lon).abs() < 0.000001
        ]

        print(f"\n{name}: {len(subset)} records")

        cols = [
            c for c in [
                "Date", "Block", "Village",
                "Latitude", "Longitude",
                "Type_of_Well", "Water_Level"
            ]
            if c in subset.columns
        ]

        print(subset[cols].drop_duplicates().head(8).to_string(index=False))

print("\nSOURCE COORDINATE TRACE COMPLETED")
