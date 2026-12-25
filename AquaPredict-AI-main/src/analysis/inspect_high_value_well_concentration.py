
import pandas as pd
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

SPLIT_DIR = PROJECT_ROOT / "data" / "processed" / "splits_v3"
REPORT_DIR = PROJECT_ROOT / "reports"

REPORT_DIR.mkdir(parents=True, exist_ok=True)

HIGH_VALUE_THRESHOLD = 30

SELECTED_BLOCKS = [
    "AJMER RURAL",
    "PEESANGAN",
    "SILORA",
    "MASUDA"
]

TARGET_CANDIDATES = [
    "Target_Water_Level",
    "Target",
    "Water_Level_Target",
    "Target_Value"
]

WELL_ID_CANDIDATES = [
    "Provisional_Well_ID",
    "Well_ID",
    "Well_ID_Provisional"
]


def identify_column(df, candidates, description, file_path):

    matches = [
        col for col in candidates
        if col in df.columns
    ]

    if len(matches) != 1:
        raise ValueError(
            f"Could not identify {description} in {file_path}.\n"
            f"Available columns: {df.columns.tolist()}"
        )

    return matches[0]


all_results = []

for horizon in [1, 2]:

    train_file = (
        SPLIT_DIR / f"horizon_{horizon}_train.csv"
    )

    if not train_file.exists():
        raise FileNotFoundError(train_file)

    df = pd.read_csv(train_file)

    target_col = identify_column(
        df,
        TARGET_CANDIDATES,
        "target column",
        train_file
    )

    well_col = identify_column(
        df,
        WELL_ID_CANDIDATES,
        "well ID column",
        train_file
    )

    required = [
        "Block",
        well_col,
        target_col
    ]

    missing = [
        col for col in required
        if col not in df.columns
    ]

    if missing:
        raise ValueError(
            f"H{horizon}: Missing columns {missing}"
        )

    df = df[required].copy()

    df["Block"] = (
        df["Block"]
        .astype(str)
        .str.strip()
        .str.upper()
    )

    df["Well_ID"] = (
        df[well_col]
        .astype(str)
        .str.strip()
    )

    df["Actual"] = pd.to_numeric(
        df[target_col],
        errors="coerce"
    )

    df = df.dropna(
        subset=["Block", "Well_ID", "Actual"]
    )

    df = df[
        (df["Well_ID"] != "") &
        (df["Well_ID"].str.lower() != "nan")
    ]

    # Keep only selected blocks and high-value observations.
    high = df[
        df["Block"].isin(SELECTED_BLOCKS) &
        (df["Actual"] >= HIGH_VALUE_THRESHOLD)
    ].copy()

    # Summarize individual well contributions.
    well_summary = (
        high.groupby(
            ["Block", "Well_ID"]
        )
        .agg(
            High_Value_Samples=("Actual", "size"),
            Minimum_Actual=("Actual", "min"),
            Maximum_Actual=("Actual", "max"),
            Mean_Actual=("Actual", "mean")
        )
        .reset_index()
    )

    well_summary.insert(
        0,
        "Horizon",
        f"H{horizon}"
    )

    all_results.append(well_summary)

    print("\n" + "=" * 75)
    print(f"HORIZON {horizon} - HIGH-VALUE WELL CONCENTRATION")
    print("=" * 75)

    for block in SELECTED_BLOCKS:

        subset = well_summary[
            well_summary["Block"] == block
        ].sort_values(
            "High_Value_Samples",
            ascending=False
        )

        if subset.empty:
            print(f"\n{block}: No high-value training observations.")
            continue

        unique_wells = len(subset)

        one_time_wells = int(
            (subset["High_Value_Samples"] == 1).sum()
        )

        repeated_wells = int(
            (subset["High_Value_Samples"] > 1).sum()
        )

        total_samples = int(
            subset["High_Value_Samples"].sum()
        )

        print(f"\n{block}")

        print(
            f"High-value samples: {total_samples} | "
            f"Contributing wells: {unique_wells} | "
            f"One-time wells: {one_time_wells} | "
            f"Repeated wells: {repeated_wells}"
        )

        print("Top 3 contributing wells:")

        print(
            subset.head(3)[
                [
                    "Well_ID",
                    "High_Value_Samples",
                    "Minimum_Actual",
                    "Maximum_Actual",
                    "Mean_Actual"
                ]
            ].round(2).to_string(index=False)
        )


# Save every contributing well, not just the top three.
final_result = pd.concat(
    all_results,
    ignore_index=True
)

output_file = (
    REPORT_DIR / "high_value_well_concentration_v3.csv"
)

final_result.to_csv(
    output_file,
    index=False,
    float_format="%.2f"
)

print("\n" + "=" * 65)
print("HIGH-VALUE WELL CONCENTRATION ANALYSIS COMPLETED")
print("=" * 65)

print(f"Individual well records: {len(final_result)}")
print(f"Detailed report: {output_file}")
