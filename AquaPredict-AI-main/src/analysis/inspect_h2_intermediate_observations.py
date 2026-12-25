
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]

split = pd.read_csv(
    ROOT / "data/processed/splits_v3/horizon_2_validation.csv"
)

curated = pd.read_csv(
    ROOT / "data/processed/ajmer_monthly_curated_v3.csv"
)

split["Origin_Date"] = pd.to_datetime(split["Origin_Date"])
split["Target_Date"] = pd.to_datetime(split["Target_Date"])
curated["Date"] = pd.to_datetime(curated["Date"])

long_gap = split[
    split["Previous_Observation_Interval_Days"] > 400
]

print("=" * 75)
print("H2 INTERMEDIATE OBSERVATIONS")
print("=" * 75)

for _, row in long_gap.iterrows():

    history = curated[
        (curated["Provisional_Well_ID"] == row["Provisional_Well_ID"])
        & (curated["Date"] > row["Origin_Date"])
        & (curated["Date"] <= row["Target_Date"])
    ].sort_values("Date")

    print(
        f"\n{row['Block']} | {row['Provisional_Well_ID']}"
    )

    print(
        history[["Date", "Water Level"]].to_string(index=False)
    )

print("\nInspection completed.")
