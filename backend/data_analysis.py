import math

import pandas as pd


MEASUREMENT_FIELDS = {
    "monthly": "Water Level",
    "quarterly_1991_2020": "Groundwater Level Quarterly Manual (meter)",
    "quarterly_2021_2025": "Groundwater Level Quarterly Manual (meter)",
}

IMPORTANT_FIELDS = (
    "District",
    "Block",
    "Tehsil",
    "Village",
    "Station",
    "Date",
    "Data Acquisition Time",
    "Latitude",
    "Longitude",
)


def _missing(series):
    return series.isna() | series.astype("string").str.strip().eq("").fillna(False)


def _date_gaps(frame, entity_field):
    dates = frame["observation_date"].dropna().drop_duplicates().sort_values()
    intervals = dates.diff().dropna().dt.total_seconds().div(86400)
    entity_intervals = []
    if entity_field in frame:
        for _, group in frame.dropna(subset=["observation_date"]).groupby(
            entity_field, dropna=True
        ):
            distinct_dates = group["observation_date"].drop_duplicates().sort_values()
            entity_intervals.extend(
                distinct_dates.diff().dropna().dt.total_seconds().div(86400).tolist()
            )

    return {
        "unique_observation_dates": int(len(dates)),
        "network_interval_days": {
            "median": round(float(intervals.median()), 2) if len(intervals) else None,
            "maximum": round(float(intervals.max()), 2) if len(intervals) else None,
        },
        "within_location_interval_days": {
            "median": round(float(pd.Series(entity_intervals).median()), 2)
            if entity_intervals
            else None,
            "maximum": round(float(max(entity_intervals)), 2)
            if entity_intervals
            else None,
        },
        "interpretation": "Observed intervals only; irregular intervals are not assumed to be missed scheduled visits.",
    }


def _trend(values, dates):
    valid = pd.DataFrame({"value": values, "date": dates}).dropna()
    numeric_values = pd.to_numeric(valid["value"], errors="coerce")
    valid = valid.loc[numeric_values.map(lambda value: pd.notna(value) and math.isfinite(float(value)))].copy()
    valid["value"] = pd.to_numeric(valid["value"], errors="coerce")
    valid = valid.drop_duplicates(subset="date", keep="last").sort_values("date")
    if len(valid) < 3:
        return None

    years = (valid["date"] - valid["date"].min()).dt.total_seconds() / (86400 * 365.2425)
    values = pd.to_numeric(valid["value"], errors="coerce")
    if values.isna().any() or years.nunique() < 2:
        return None
    mean_year = float(years.mean())
    mean_value = float(values.mean())
    denominator = float(((years - mean_year) ** 2).sum())
    if not denominator:
        return None
    slope = float((((years - mean_year) * (values - mean_value)).sum()) / denominator)
    return {
        "value_change_per_year": round(slope, 6),
        "raw_value_direction": "increasing" if slope > 0 else "decreasing" if slope < 0 else "flat",
        "observations_used": int(len(valid)),
        "interpretation": "Descriptive linear slope of the source field; not a forecast or confirmed groundwater-decline classification.",
    }


def build_data_quality(frame, dataset):
    measurement_field = MEASUREMENT_FIELDS[dataset]
    source_records = len(frame)
    important = {}
    for field in IMPORTANT_FIELDS + (measurement_field,):
        if field not in frame:
            important[field] = {"available": False, "missing_count": None, "missing_percent": None}
            continue
        missing = int(_missing(frame[field]).sum())
        important[field] = {
            "available": True,
            "missing_count": missing,
            "missing_percent": round(missing * 100 / source_records, 3) if source_records else 0.0,
        }

    key_fields = (
        ["Station", "observation_date"]
        if "Station" in frame
        else [field for field in ("Block", "Village", "Latitude", "Longitude", "observation_date") if field in frame]
    )
    eligible = frame
    for field in key_fields:
        eligible = eligible.loc[~_missing(eligible[field])]
    duplicate_mask = eligible.duplicated(subset=key_fields, keep=False) if len(key_fields) > 1 else pd.Series(False, index=eligible.index)
    duplicate_rows = int(duplicate_mask.sum())
    duplicate_groups = int(
        eligible.loc[duplicate_mask].groupby(key_fields, dropna=False).ngroups
    ) if duplicate_rows else 0

    numeric = pd.to_numeric(frame[measurement_field], errors="coerce")
    source_present = ~_missing(frame[measurement_field])
    nonnumeric = source_present & numeric.isna()
    finite_mask = numeric.map(lambda value: pd.notna(value) and math.isfinite(float(value)))
    nonfinite = source_present & numeric.notna() & ~finite_mask
    finite_numeric = numeric[finite_mask]
    q1 = float(finite_numeric.quantile(0.25)) if len(finite_numeric) else None
    q3 = float(finite_numeric.quantile(0.75)) if len(finite_numeric) else None
    lower_fence = q1 - 1.5 * (q3 - q1) if q1 is not None else None
    upper_fence = q3 + 1.5 * (q3 - q1) if q3 is not None else None
    outlier_mask = finite_mask & (numeric.lt(lower_fence) | numeric.gt(upper_fence)) if lower_fence is not None else pd.Series(False, index=frame.index)

    latitude = pd.to_numeric(frame.get("Latitude", pd.Series(index=frame.index, dtype="object")), errors="coerce")
    longitude = pd.to_numeric(frame.get("Longitude", pd.Series(index=frame.index, dtype="object")), errors="coerce")
    both_present = latitude.notna() & longitude.notna()
    invalid_latitude = latitude.notna() & ~latitude.between(-90, 90)
    invalid_longitude = longitude.notna() & ~longitude.between(-180, 180)

    valid_dates = frame["observation_date"].dropna()
    entity_field = "Station" if "Station" in frame else "Village"
    years = sorted(valid_dates.dt.year.unique().tolist())

    return {
        "dataset": dataset,
        "cadence": "monthly" if dataset == "monthly" else "quarterly source",
        "measurement_field": measurement_field,
        "records": int(source_records),
        "missing_values": important,
        "duplicates": {
            "identity_date_fields": key_fields,
            "duplicate_groups": duplicate_groups,
            "duplicate_rows_involved": duplicate_rows,
            "method": "Station plus date for quarterly sources; block, village, coordinates, and date for monthly source. Rows are flagged, never removed.",
        },
        "measurements": {
            "numeric_values": int(finite_numeric.size),
            "missing_values": int(_missing(frame[measurement_field]).sum()),
            "non_numeric_values": int(nonnumeric.sum()),
            "non_finite_values": int(nonfinite.sum()),
            "iqr_outlier_flags": int(outlier_mask.sum()),
            "iqr_fences": {
                "lower": round(lower_fence, 6) if lower_fence is not None else None,
                "upper": round(upper_fence, 6) if upper_fence is not None else None,
            },
            "outlier_method": "1.5 × IQR fences applied within this dataset; flags indicate statistical review candidates, not invalid measurements.",
        },
        "coordinates": {
            "records_with_both_numeric": int(both_present.sum()),
            "missing_or_non_numeric_latitude": int(latitude.isna().sum()),
            "missing_or_non_numeric_longitude": int(longitude.isna().sum()),
            "out_of_range_latitude": int(invalid_latitude.sum()),
            "out_of_range_longitude": int(invalid_longitude.sum()),
            "valid_pair_count": int((latitude.between(-90, 90) & longitude.between(-180, 180)).sum()),
        },
        "date_coverage": {
            "earliest": valid_dates.min().strftime("%Y-%m-%d") if len(valid_dates) else None,
            "latest": valid_dates.max().strftime("%Y-%m-%d") if len(valid_dates) else None,
            "calendar_years_with_observations": years,
            "gaps": _date_gaps(frame, entity_field),
        },
        "limitations": [
            "All calculations are restricted to Ajmer rows selected by the source District field.",
            "Monthly Water Level has no explicit unit in the supplied column name and is kept separate from quarterly meter values.",
            "Missingness, duplicate candidates, coordinate errors, and IQR flags are reported without changing or dropping source records.",
        ],
    }


def build_group_analysis(frame, dataset, group_by, limit=100):
    if group_by not in frame:
        raise ValueError(f"Grouping field '{group_by}' is unavailable for {dataset}.")
    measurement_field = MEASUREMENT_FIELDS[dataset]
    rows = []
    for name, group in frame.groupby(group_by, dropna=False):
        levels = pd.to_numeric(group[measurement_field], errors="coerce")
        finite_levels = levels[levels.map(lambda value: pd.notna(value) and math.isfinite(float(value)))]
        valid = pd.DataFrame({"date": group["observation_date"], "value": levels}).dropna()
        dates = valid["date"]
        rows.append({
            "group": "[missing]" if pd.isna(name) else str(name),
            "records": int(len(group)),
            "valid_measurements": int(finite_levels.size),
            "mean": round(float(finite_levels.mean()), 4) if len(finite_levels) else None,
            "median": round(float(finite_levels.median()), 4) if len(finite_levels) else None,
            "minimum": round(float(finite_levels.min()), 4) if len(finite_levels) else None,
            "maximum": round(float(finite_levels.max()), 4) if len(finite_levels) else None,
            "earliest": dates.min().strftime("%Y-%m-%d") if len(dates) else None,
            "latest": dates.max().strftime("%Y-%m-%d") if len(dates) else None,
            "descriptive_trend": _trend(levels, group["observation_date"]),
        })
    rows.sort(key=lambda row: row["records"], reverse=True)
    return {
        "dataset": dataset,
        "group_by": group_by,
        "measurement_field": measurement_field,
        "groups_returned": min(len(rows), limit),
        "groups_available": len(rows),
        "groups": rows[:limit],
        "trend_method": "Ordinary least-squares slope against elapsed years per group, requiring at least three distinct dated values; raw source-field direction only.",
        "limitations": "Descriptive summaries do not adjust for seasonality or hydrology and do not establish causal decline or predict future levels.",
    }
