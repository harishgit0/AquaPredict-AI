
import pandas as pd
from pathlib import Path

# ==========================================
# AQUAPREDICT AI - DATA INSPECTION MODULE
# ==========================================

ROOT = Path(__file__).resolve().parent.parent

RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
REPORT_DIR = ROOT / "reports"

PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)

DATASETS = {
    "quarterly_1991_2020": {
        "file": "rajasthan_gw_manual_quarterly_1991_2020.csv",
        "date": "Data Acquisition Time",
        "level": "Groundwater Level Quarterly Manual (meter)"
    },
    "quarterly_2021_2025": {
        "file": "rajasthan_gw_manual_quarterly_2021_2025.csv",
        "date": "Data Acquisition Time",
        "level": "Groundwater Level Quarterly Manual (meter)"
    },
    "monthly_2011_2024": {
        "file": "rajasthan_gw_manual_monthly_2011_2024.csv",
        "date": "Date",
        "level": "Water Level"
    }
}

report = []
quarterly_ajmer = []


def log(message):
    print(message)
    report.append(str(message))


def inspect_dataset(name, config):

    filepath = RAW_DIR / config["file"]

    if not filepath.exists():
        log(f"\nERROR: File not found: {filepath}")
        return

    df = pd.read_csv(filepath, low_memory=False)

    district_col = "District"

    # Standardize district names
    df[district_col] = (
        df[district_col]
        .astype(str)
        .str.strip()
        .str.upper()
    )

    # Parse observation dates
    df[config["date"]] = pd.to_datetime(
        df[config["date"]],
        dayfirst=True,
        errors="coerce"
    )

    # Convert measurement into numeric format
    df[config["level"]] = pd.to_numeric(
        df[config["level"]],
        errors="coerce"
    )

    # Extract Ajmer records
    ajmer = df[df["District"] == "AJMER"].copy()

    log("\n" + "=" * 65)
    log(f"DATASET: {name}")
    log("=" * 65)

    log(f"Total Rajasthan records: {len(df):,}")
    log(f"Ajmer records: {len(ajmer):,}")

    log(f"Columns: {len(df.columns)}")
    log(f"Duplicate rows: {df.duplicated().sum():,}")

    log(
        f"Missing groundwater measurements: "
        f"{df[config['level']].isna().sum():,}"
    )

    log(
        f"Ajmer missing measurements: "
        f"{ajmer[config['level']].isna().sum():,}"
    )

    log(
        f"Ajmer observation period: "
        f"{ajmer[config['date']].min()} to "
        f"{ajmer[config['date']].max()}"
    )

    log(
        f"Ajmer valid groundwater observations: "
        f"{ajmer[config['level']].count():,}"
    )

    log(
        f"Ajmer average measurement: "
        f"{ajmer[config['level']].mean():.2f} metres"
    )

    log(
        f"Ajmer minimum measurement: "
        f"{ajmer[config['level']].min():.2f} metres"
    )

    log(
        f"Ajmer maximum measurement: "
        f"{ajmer[config['level']].max():.2f} metres"
    )

    # Save Ajmer records separately
    output_name = f"ajmer_{name}.csv"

    ajmer.to_csv(
        PROCESSED_DIR / output_name,
        index=False
    )

    log(f"Saved: data/processed/{output_name}")

    if name.startswith("quarterly"):
        ajmer["source_dataset"] = name
        quarterly_ajmer.append(ajmer)


def main():

    log("AQUAPREDICT AI - DATA INSPECTION")
    log("Starting dataset inspection...")

    for name, config in DATASETS.items():
        inspect_dataset(name, config)

    # Combine quarterly Ajmer datasets
    if quarterly_ajmer:

        combined = pd.concat(
            quarterly_ajmer,
            ignore_index=True
        )

        combined = combined.sort_values(
            by=["Station", "Data Acquisition Time"]
        )

        combined.to_csv(
            PROCESSED_DIR / "ajmer_quarterly_combined.csv",
            index=False
        )

        log("\nCombined quarterly Ajmer dataset saved.")
        log(f"Combined Ajmer records: {len(combined):,}")

    # Save complete inspection report
    report_path = REPORT_DIR / "data_inspection_report.txt"

    report_path.write_text(
        "\n".join(report),
        encoding="utf-8"
    )

    log(f"\nReport saved: {report_path}")

    print("\nDATA INSPECTION COMPLETED!")


if __name__ == "__main__":
    main()
