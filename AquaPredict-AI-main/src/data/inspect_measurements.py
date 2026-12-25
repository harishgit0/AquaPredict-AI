
from pathlib import Path
import pandas as pd

# --------------------------------------------------
# PATH CONFIGURATION
# --------------------------------------------------

ROOT = Path(__file__).resolve().parent.parent

FILE = (
    ROOT / "data" / "raw"
    / "rajasthan_gw_manual_monthly_2011_2024.csv"
)

print("\nAQUAPREDICT AI - MEASUREMENT INSPECTION\n")

if not FILE.exists():
    raise FileNotFoundError(f"Dataset not found: {FILE}")

df = pd.read_csv(FILE, low_memory=False)

# Standardize column names
df.columns = df.columns.str.strip()

# --------------------------------------------------
# FILTER AJMER
# --------------------------------------------------

df["District"] = (
    df["District"].astype(str).str.strip().str.upper()
)

ajmer = df[df["District"] == "AJMER"].copy()

# Standardize text fields
for col in [
    "Village", "Block", "Hyd_Formation",
    "Type of Well", "Agency"
]:
    if col in ajmer.columns:
        ajmer[col] = (
            ajmer[col].astype("string").str.strip()
        )

# --------------------------------------------------
# DATE PARSING
# --------------------------------------------------

print("RAW DATE VALUES (before parsing):")

print(
    ajmer["Date"]
    .head(10)
    .map(repr)
    .to_string(index=False)
)

print("\nOriginal date column type:", ajmer["Date"].dtype)

# Parse dates in YYYY-MM-DD order
ajmer["Date"] = pd.to_datetime(
    ajmer["Date"].astype("string").str.strip(),
    errors="coerce",
    dayfirst=False
)

# --------------------------------------------------
# NUMERIC CONVERSION
# --------------------------------------------------

measurement_columns = [
    "Water Level",
    "Depth_bgl",
    "RL (m)"
]

for col in measurement_columns:
    ajmer[col] = pd.to_numeric(
        ajmer[col],
        errors="coerce"
    )

# --------------------------------------------------
# 1. MEASUREMENT SUMMARY
# --------------------------------------------------

print("\n" + "=" * 65)
print("1. MEASUREMENT SUMMARY")
print("=" * 65)

print(
    ajmer[measurement_columns]
    .describe()
    .round(3)
)

# --------------------------------------------------
# 2. FIRST 10 RECORDS
# --------------------------------------------------

print("\n" + "=" * 65)
print("2. FIRST 10 RECORDS")
print("=" * 65)

display_columns = [
    "Block", "Village", "Hyd_Formation",
    "Type of Well", "Date",
    "Water Level", "Depth_bgl", "RL (m)"
]

print(
    ajmer[display_columns]
    .head(10)
    .to_string(index=False)
)

# --------------------------------------------------
# 3. DATE VALIDATION
# --------------------------------------------------

print("\n" + "=" * 65)
print("3. DATE VALIDATION")
print("=" * 65)

print("First date:", ajmer["Date"].min())
print("Last date:", ajmer["Date"].max())
print("Invalid dates:", ajmer["Date"].isna().sum())

print(
    "Unique observation dates:",
    ajmer["Date"].nunique()
)

# --------------------------------------------------
# 4. MEASUREMENT CORRELATION
# --------------------------------------------------

print("\n" + "=" * 65)
print("4. MEASUREMENT CORRELATION")
print("=" * 65)

print(
    ajmer[measurement_columns]
    .corr()
    .round(3)
)

# --------------------------------------------------
# 5. MISSING VALUES
# --------------------------------------------------

print("\n" + "=" * 65)
print("5. MISSING VALUES")
print("=" * 65)

print(
    ajmer[measurement_columns].isnull().sum()
)

# --------------------------------------------------
# 6. DUPLICATE INVESTIGATION
# --------------------------------------------------

print("\n" + "=" * 65)
print("6. DUPLICATE INVESTIGATION")
print("=" * 65)

print(
    "Complete duplicate rows:",
    ajmer.duplicated().sum()
)

identity_columns = [
    "Block",
    "Village",
    "Date",
    "Hyd_Formation",
    "Type of Well",
    "Agency"
]

valid_dates = ajmer[ajmer["Date"].notna()].copy()

print(
    "Repeated location/date combinations:",
    valid_dates.duplicated(
        subset=identity_columns,
        keep=False
    ).sum()
)

print("\nSample repeated location/date records:")

repeated = valid_dates[
    valid_dates.duplicated(
        subset=identity_columns,
        keep=False
    )
]

print(
    repeated[
        identity_columns + [
            "Water Level", "Depth_bgl"
        ]
    ]
    .head(15)
    .to_string(index=False)
)

# --------------------------------------------------
# 7. LOCATION IDENTIFIER INSPECTION
# --------------------------------------------------

print("\n" + "=" * 65)
print("7. LOCATION IDENTIFIER INSPECTION")
print("=" * 65)

for col in [
    "Village", "Block", "Grampanchayat",
    "Latitude", "Longitude", "Type of Well",
    "Hyd_Formation", "Agency"
]:
    if col in ajmer.columns:
        print(
            f"{col}: "
            f"{ajmer[col].nunique(dropna=True)} unique values"
        )

# --------------------------------------------------
# 8. COMPLETION
# --------------------------------------------------

print("\n" + "=" * 65)
print("MEASUREMENT INSPECTION FINISHED")
print("=" * 65)
