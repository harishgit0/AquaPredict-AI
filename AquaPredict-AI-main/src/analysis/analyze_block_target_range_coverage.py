
import pandas as pd
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

SPLIT_DIR = PROJECT_ROOT / "data" / "processed" / "splits_v3"
REPORT_DIR = PROJECT_ROOT / "reports"

REPORT_DIR.mkdir(parents=True, exist_ok=True)

RANGES = [
    "Below 10",
    "10-20",
    "20-30",
    "30 and above"
]

TARGET_CANDIDATES = [
    "Target_Water_Level",
    "Target",
    "Water_Level_Target",
    "Target_Value"
]


def identify_target_column(df, file_path):

    matches = [
        col for col in TARGET_CANDIDATES
        if col in df.columns
    ]

    if len(matches) != 1:
        raise ValueError(
            f"Could not identify target column in {file_path}.\n"
            f"Available columns: {df.columns.tolist()}"
        )

    return matches[0]


def prepare_split(df, target_col, split_name):

    required = ["Block", target_col]

    missing = [
        col for col in required
        if col not in df.columns
    ]

    if missing:
        raise ValueError(
            f"{split_name}: Missing columns {missing}"
        )

    data = df[["Block", target_col]].copy()

    data = data.dropna(
        subset=["Block", target_col]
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

    data["Target_Range"] = pd.cut(
        data["Actual"],
        bins=[
            -float("inf"),
            10,
            20,
            30,
            float("inf")
        ],
        labels=RANGES,
        right=False
    )

    data["Split"] = split_name

    return data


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

    train = pd.read_csv(train_file)
    validation = pd.read_csv(validation_file)

    train_target = identify_target_column(
        train, train_file
    )

    validation_target = identify_target_column(
        validation, validation_file
    )

    if train_target != validation_target:
        raise ValueError(
            f"H{horizon}: Target column mismatch."
        )

    train_data = prepare_split(
        train,
        train_target,
        "Train"
    )

    validation_data = prepare_split(
        validation,
        validation_target,
        "Validation"
    )

    combined = pd.concat(
        [train_data, validation_data],
        ignore_index=True
    )

    counts = (
        combined.groupby(
            ["Block", "Split", "Target_Range"],
            observed=False
        )
        .size()
        .unstack(
            ["Split", "Target_Range"],
            fill_value=0
        )
    )

    expected_columns = pd.MultiIndex.from_product(
        [
            ["Train", "Validation"],
            RANGES
        ],
        names=["Split", "Target_Range"]
    )

    counts = counts.reindex(
        columns=expected_columns,
        fill_value=0
    )

    train_totals = counts["Train"].sum(axis=1)

    validation_totals = counts["Validation"].sum(axis=1)

    rows = []

    for block in counts.index:

        for target_range in RANGES:

            train_samples = int(
                counts.loc[
                    block,
                    ("Train", target_range)
                ]
            )

            validation_samples = int(
                counts.loc[
                    block,
                    ("Validation", target_range)
                ]
            )

            train_total = int(
                train_totals.loc[block]
            )

            validation_total = int(
                validation_totals.loc[block]
            )

            train_percent = (
                train_samples / train_total * 100
                if train_total > 0
                else 0.0
            )

            validation_percent = (
                validation_samples / validation_total * 100
                if validation_total > 0
                else 0.0
            )

            rows.append({

                "Horizon": f"H{horizon}",

                "Block": block,

                "Target_Range": target_range,

                "Train_Samples": train_samples,

                "Train_Percent": train_percent,

                "Validation_Samples": validation_samples,

                "Validation_Percent": validation_percent,

                "Train_Block_Total": train_total,

                "Validation_Block_Total": validation_total

            })

    result = pd.DataFrame(rows)

    all_results.append(result)


# Combine both horizons.
final_result = pd.concat(
    all_results,
    ignore_index=True
)

# Save complete diagnostic results.
output_file = (
    REPORT_DIR / "block_target_range_coverage_v3.csv"
)

final_result.to_csv(
    output_file,
    index=False,
    float_format="%.2f"
)


# Display only the high-value target range.
high_value = final_result[
    final_result["Target_Range"] == "30 and above"
].copy()

print("\n" + "=" * 75)
print("HIGH-VALUE TRAINING VS VALIDATION COVERAGE (30 AND ABOVE)")
print("=" * 75)

for horizon in ["H1", "H2"]:

    subset = high_value[
        high_value["Horizon"] == horizon
    ].sort_values(
        "Validation_Samples",
        ascending=False
    )

    print(f"\n{horizon}")

    print(
        subset[
            [
                "Block",
                "Train_Samples",
                "Train_Percent",
                "Validation_Samples",
                "Validation_Percent"
            ]
        ].round(1).to_string(index=False)
    )


print("\n" + "=" * 65)
print("BLOCK TARGET RANGE COVERAGE ANALYSIS COMPLETED")
print("=" * 65)

print(f"Detailed report saved: {output_file}")
print(f"Total diagnostic rows: {len(final_result)}")
