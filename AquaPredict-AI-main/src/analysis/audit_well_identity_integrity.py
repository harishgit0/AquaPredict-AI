
import pandas as pd
from pathlib import Path

PATH = Path("data/processed/ajmer_monthly_curated_v3.csv")

df = pd.read_csv(PATH)

print("=" * 60)
print("WELL IDENTITY INTEGRITY AUDIT")
print("=" * 60)

# 1. Missing identities
missing = df["Provisional_Well_ID"].isna()

print("\n1. MISSING IDENTITIES")
print("Total records:", len(df))
print("Missing IDs:", missing.sum())
print("Records with IDs:", (~missing).sum())

# 2. Duplicate dates within provisional wells
identified = df[~missing].copy()

identified["Date"] = pd.to_datetime(
    identified["Date"], errors="coerce"
)

duplicates = identified.duplicated(
    subset=["Provisional_Well_ID", "Date"],
    keep=False
)

print("\n2. DUPLICATE WELL-DATE RECORDS")
print("Duplicate rows:", duplicates.sum())

if duplicates.any():
    print(
        identified.loc[
            duplicates,
            ["Provisional_Well_ID", "Date", "Block", "Village"]
        ].head(10).to_string(index=False)
    )

# 3. IDs associated with multiple well types
type_col = "Type of Well"

type_counts = (
    identified.groupby("Provisional_Well_ID")[type_col]
    .nunique(dropna=True)
)

conflicting_ids = type_counts[type_counts > 1]

print("\n3. WELL IDs WITH MULTIPLE WELL TYPES")
print("Conflicting IDs:", len(conflicting_ids))

if len(conflicting_ids):
    print(conflicting_ids.head(10).to_string())

# 4. Summary
print("\n4. ID SUMMARY")
print("Unique provisional wells:",
      identified["Provisional_Well_ID"].nunique())

print("Records with valid dates:",
      identified["Date"].notna().sum())

print("\nAUDIT COMPLETED")
