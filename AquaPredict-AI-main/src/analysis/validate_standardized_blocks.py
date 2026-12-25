
import pandas as pd
from pathlib import Path

PATH = Path("data/processed/ajmer_monthly_curated_v3.csv")

df = pd.read_csv(PATH)

print("=" * 60)
print("STANDARDIZED BLOCK VALIDATION")
print("=" * 60)

# Check whether villages occur under multiple canonical blocks.
village_blocks = (
    df.groupby("Village")["Block"]
    .nunique()
)

conflicts = village_blocks[village_blocks > 1]

print("\nVILLAGES ASSIGNED TO MULTIPLE BLOCKS:", len(conflicts))

if len(conflicts):
    print("\nTop conflicting villages:")
    print(conflicts.sort_values(ascending=False).head(15).to_string())

# Check original-to-canonical mapping.
mapping = (
    df.groupby(["Block_Original", "Block"])
    .size()
    .reset_index(name="Records")
)

print("\nORIGINAL TO STANDARDIZED MAPPING:")
print(mapping.to_string(index=False))

# Check coordinate assignments.
coordinate_blocks = (
    df.groupby(["Latitude", "Longitude"])["Block"]
    .nunique()
)

print(
    "\nCOORDINATES ASSIGNED TO MULTIPLE BLOCKS:",
    (coordinate_blocks > 1).sum()
)

print("\nVALIDATION COMPLETED")
