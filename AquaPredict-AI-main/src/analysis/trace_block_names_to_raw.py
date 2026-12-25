
import pandas as pd
from pathlib import Path

RAW_DIR = Path("data/raw")

files = [
    "rajasthan_gw_manual_monthly_2011_2024.csv",
    "rajasthan_gw_manual_quarterly_1991_2020.csv",
    "rajasthan_gw_manual_quarterly_2021_2025.csv"
]

names = [
    "BHINAI", "BHINAY",
    "MASOODA", "MASUDA",
    "PISANGAN", "PEESANGAN"
]

for filename in files:

    path = RAW_DIR / filename

    if not path.exists():
        continue

    df = pd.read_csv(path, low_memory=False)

    block_col = next(
        (c for c in df.columns if c.strip().lower() == "block"),
        None
    )

    if block_col is None:
        print(f"\n{filename}: Block column missing")
        continue

    blocks = df[block_col].astype(str).str.strip().str.upper()

    counts = blocks[blocks.isin(names)].value_counts()

    print(f"\n{filename}")

    for name in names:
        print(f"{name:<12} {counts.get(name, 0)}")

print("\nAUDIT COMPLETED")
