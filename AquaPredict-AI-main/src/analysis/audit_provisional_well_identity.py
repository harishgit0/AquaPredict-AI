
import pandas as pd
from pathlib import Path

PATH = Path("data/processed/ajmer_monthly_curated_v3.csv")

df = pd.read_csv(PATH)

lat = 26.605958
lon = 74.705339

subset = df[
    ((df["Latitude"] - lat).abs() < 0.000001) &
    ((df["Longitude"] - lon).abs() < 0.000001)
].copy()

print("=" * 60)
print("DANTRI / PHARKIYA IDENTITY INVESTIGATION")
print("=" * 60)

print("\nAVAILABLE COLUMNS:")
print(", ".join(df.columns))

print("\nSUMMARY")
print("Total records:", len(subset))
print("Missing IDs:", subset["Provisional_Well_ID"].isna().sum())

print("\nGROUPED BY ID")

group_columns = [
    "Provisional_Well_ID",
    "Block_Original",
    "Block",
    "Village"
]

summary = (
    subset.groupby(group_columns, dropna=False)
    .agg(
        Records=("Date", "count"),
        First_Date=("Date", "min"),
        Last_Date=("Date", "max")
    )
    .reset_index()
)

print(summary.to_string(index=False))

print("\nMISSING ID RECORDS")

missing = subset[subset["Provisional_Well_ID"].isna()]

print(missing.to_string(index=False))

print("\nINVESTIGATION COMPLETED")
