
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
curated["Date"] = pd.to_datetime(curated["Date"])

long_gap = split[
    split["Previous_Observation_Interval_Days"] > 400
].copy()

print("=" * 75)
print("H2 LONG-GAP WELL HISTORY INSPECTION")
print("=" * 75)

for _, row in long_gap.iterrows():
    history = curated[
        (curated["Provisional_Well_ID"] == row["Provisional_Well_ID"])
        & (curated["Date"] <= row["Origin_Date"])
    ].sort_values("Date").tail(4).copy()

    history["Gap_Days"] = (
        history["Date"].diff().dt.days
    )

    print(
        f"\n{row['Block']} | {row['Provisional_Well_ID']}"
    )
    print(
        f"Origin: {row['Origin_Date'].date()} | "
        f"Target: {row['Target_Date']} | "
        f"Previous gap: "
        f"{row['Previous_Observation_Interval_Days']} days"
    )

    print(
        history[
            [
                "Date",
                "Water Level",
                "Type of Well",
                "Well_Type_Provenance",
                "Gap_Days",
            ]
        ].to_string(index=False)
    )

print("\nInspection completed.")
