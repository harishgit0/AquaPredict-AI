
import pandas as pd
from pathlib import Path

INPUT_PATH = Path(
    "data/processed/ajmer_monthly_curated_v2.csv"
)

OUTPUT_PATH = Path(
    "data/processed/ajmer_monthly_curated_v3.csv"
)

MAPPING = {
    "BHINAI": "BHINAY",
    "BHINAY": "BHINAY",
    "MASOODA": "MASUDA",
    "MASUDA": "MASUDA",
    "PISANGAN": "PEESANGAN",
    "PEESANGAN": "PEESANGAN",
}

df = pd.read_csv(INPUT_PATH)

if "Block" not in df.columns:
    raise ValueError("Block column not found.")

if "Block_Original" in df.columns:
    raise ValueError("Block_Original already exists. Check input.")

df["Block_Original"] = (
    df["Block"].fillna("").astype(str).str.strip().str.upper()
)

df["Block"] = df["Block_Original"].map(
    lambda x: MAPPING.get(x, x)
)

df.to_csv(OUTPUT_PATH, index=False)

print("=" * 55)
print("BLOCK STANDARDIZATION AUDIT")
print("=" * 55)

print(f"Original records: {len(df)}")
print(f"Standardized records: {len(df)}")

print("\nORIGINAL LABEL COUNTS")
print(df["Block_Original"].value_counts().to_string())

print("\nSTANDARDIZED LABEL COUNTS")
print(df["Block"].value_counts().to_string())

print("\nCHANGED RECORDS:",
      (df["Block"] != df["Block_Original"]).sum())

print("\nOUTPUT:", OUTPUT_PATH)
print("\nSTANDARDIZATION COMPLETED")
