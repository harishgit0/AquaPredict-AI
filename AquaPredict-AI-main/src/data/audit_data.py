
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data" / "processed"

FILES = {
    "Quarterly 2011-2020": (
        "ajmer_quarterly_1991_2020.csv",
        "Data Acquisition Time"
    ),
    "Quarterly 2021-2025": (
        "ajmer_quarterly_2021_2025.csv",
        "Data Acquisition Time"
    ),
    "Monthly 2011-2024": (
        "ajmer_monthly_2011_2024.csv",
        "Date"
    ),
}

print("\nAQUAPREDICT AI - DATA QUALITY AUDIT")

for name, (filename, date_column) in FILES.items():
    path = DATA_DIR / filename
    df = pd.read_csv(path, low_memory=False)

    print("\n" + "=" * 65)
    print(name)
    print("=" * 65)

    print("\nColumns:")
    for column in df.columns:
        print(" -", column)

    print("\nDuplicate rows:", df.duplicated().sum())

    print("\nFirst 3 records:")
    print(df.head(3).to_string(index=False))

    if date_column in df.columns:
        dates = pd.to_datetime(
            df[date_column],
            errors="coerce",
            dayfirst=True
        )

        print("\nDate interval between consecutive records:")
        intervals = dates.dropna().sort_values().diff().dt.days
        print(intervals.value_counts().head(10).to_string())

    print("\nMissing values by column:")
    missing = df.isna().sum()
    print(missing[missing > 0].to_string() or "No missing values")

print("\nAUDIT FINISHED")
