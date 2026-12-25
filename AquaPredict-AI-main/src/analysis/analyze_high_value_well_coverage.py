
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
            f"Could not uniquely identify {description} "
            f"in {file_path}.\n"
            f"Available columns: {df.columns.tolist()}"
        )

    return matches[0]


def prepare_data(df, split_name, horizon, file_path):

    target_col = identify_column(
        df,
        TARGET_CANDIDATES,
        "target column",
        file_path
    )

    well_col = identify_column(
        df,
        WELL_ID_CANDIDATES,
        "well ID column",
        file_path
    )

    required = ["Block", target_col, well_col]

    missing = [
        col for col in required
        if col not in df.columns
    ]

    if missing:
        raise ValueError(
            f"{split_name} H{horizon}: Missing columns {missing}"
        )

    data = df[required].copy()

    data = data.dropna(
        subset=["Block", target_col, well_col]
    )

    data["Block"] = (
        data["Block"]
        .astype(str)
        .str.strip()
        .str.upper()
    )

    data["Actual"] = pd.to_numeric(
        data[target_col],
        errors="coerce"
    )

    data = data.dropna(
        subset=["Actual"]
    )

    data["Well_ID"] = (
        data[well_col]
        .astype(str)
        .str.strip()
    )

    data = data[
        (data["Well_ID"] != "") &
        (data["Well_ID"].str.lower() != "nan")
    ]

    data["High_Value"] = (
        data["Actual"] >= HIGH_VALUE_THRESHOLD
    )

    return data


def summarize_split(data, split_name):

    rows = []

    for block, group in data.groupby("Block"):

        total_wells = group["Well_ID"].nunique()

        high = group[
            group["High_Value"]
        ]

        high_samples = len(high)

        high_wells = high["Well_ID"].nunique()

        high_well_percentage = (
            high_wells / total_wells * 100
            if total_wells > 0
            else 0.0
        )

        if high_samples > 0:

            samples_per_well = (
                high.groupby("Well_ID")
                .size()
            )

            max_samples_per_well = int(
                samples_per_well.max()
            )

            mean_samples_per_high_value_well = (
                samples_per_well.mean()
            )

        else:

            max_samples_per_well = 0

            mean_samples_per_high_value_well = 0.0

        rows.append({

            "Block": block,

            f"{split_name}_Total_Wells": total_wells,

            f"{split_name}_High_Samples": high_samples,

            f"{split_name}_High_Value_Wells": high_wells,

            f"{split_name}_High_Well_Percent": (
                high_well_percentage
            ),

            f"{split_name}_Max_Samples_One_Well": (
                max_samples_per_well
            ),

            f"{split_name}_Mean_Samples_Per_High_Well": (
                mean_samples_per_high_value_well
            )

        })

    return pd.DataFrame(rows)


all_results = []

for horizon in [1, 2]:

    train_file = (
        SPLIT_DIR / f"horizon_{horizon}_train.csv"
    )

    validation_file = (
        SPLIT_DIR / f"horizon_{horizon}_validation.csv"
    )

    if not train_file.exists():
        raise FileNotFoundError(train_file)

    if not validation_file.exists():
        raise FileNotFoundError(validation_file)

    train_raw = pd.read_csv(train_file)

    validation_raw = pd.read_csv(validation_file)

    train = prepare_data(
        train_raw,
        "Train",
        horizon,
        train_file
    )

    validation = prepare_data(
        validation_raw,
        "Validation",
        horizon,
        validation_file
    )

    train_summary = summarize_split(
        train,
        "Train"
    )

    validation_summary = summarize_split(
        validation,
        "Validation"
    )

    result = train_summary.merge(
        validation_summary,
        on="Block",
        how="outer"
    )

    result = result.fillna(0)

    result.insert(
        0,
        "Horizon",
        f"H{horizon}"
    )

    all_results.append(result)


# Combine H1 and H2.
final_result = pd.concat(
    all_results,
    ignore_index=True
)

# Save complete results for every block.
output_file = (
    REPORT_DIR / "high_value_well_coverage_v3.csv"
)

final_result.to_csv(
    output_file,
    index=False,
    float_format="%.2f"
)


# Display only selected blocks.
print("\n" + "=" * 75)
print("HIGH-VALUE WELL DIVERSITY - SELECTED BLOCKS")
print("=" * 75)

display_columns = [
    "Block",
    "Train_High_Samples",
    "Train_High_Value_Wells",
    "Train_Total_Wells",
    "Train_Max_Samples_One_Well",
    "Validation_High_Samples",
    "Validation_High_Value_Wells",
    "Validation_Total_Wells"
]

for horizon in ["H1", "H2"]:

    subset = final_result[
        (final_result["Horizon"] == horizon) &
        (final_result["Block"].isin(SELECTED_BLOCKS))
    ].copy()

    subset = subset.sort_values(
        "Block"
    )

    print(f"\n{horizon}")

    if subset.empty:

        print("No matching blocks found.")

    else:

        print(
            subset[display_columns]
            .round(1)
            .to_string(index=False)
        )


print("\n" + "=" * 65)
print("HIGH-VALUE WELL COVERAGE ANALYSIS COMPLETED")
print("=" * 65)

print(f"Detailed report saved: {output_file}")
print(f"Total block-horizon rows: {len(final_result)}")
