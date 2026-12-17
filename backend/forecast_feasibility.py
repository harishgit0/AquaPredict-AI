import math

import pandas as pd


MONTHLY_FILENAME = "rajasthan_gw_manual_monthly_2011_2024.csv"
DATE_FORMAT = "%d-%m-%Y"
HORIZONS = (6, 12)
HORIZON_TOLERANCE_DAYS = 30


def _normal_text(series):
    return series.astype("string").str.strip().str.upper().replace("", pd.NA)


def _finite(series):
    numeric = pd.to_numeric(series, errors="coerce")
    return numeric, numeric.map(lambda value: pd.notna(value) and math.isfinite(float(value)))


def _well_profiles(frame):
    valid_identity = frame["Latitude"].notna() & frame["Longitude"].notna() & frame["Type of Well"].notna()
    selected = frame.loc[valid_identity].copy()
    identity_columns = ["Latitude", "Longitude", "Type of Well"]
    profiles = []

    for (latitude, longitude, well_type), group in selected.groupby(identity_columns, dropna=False, sort=False):
        valid_observations = group.loc[group["valid_measurement"] & group["observation_date"].notna()]
        dates = valid_observations["observation_date"].drop_duplicates().sort_values()
        gaps = dates.diff().dropna().dt.total_seconds().div(86400)
        dated = group["observation_date"].dropna()
        measurement_missing = group["Water Level"].isna() | group["Water Level"].astype("string").str.strip().eq("").fillna(False)
        profiles.append({
            "inferred_well_key": f"{latitude!r}|{longitude!r}|{well_type}",
            "latitude": float(latitude),
            "longitude": float(longitude),
            "well_type": well_type,
            "source_record_count": int(len(group)),
            "unique_observation_dates": int(group["observation_date"].nunique()),
            "valid_observation_count": int(valid_observations.shape[0]),
            "unique_valid_observation_dates": int(len(dates)),
            "missing_measurement_count": int(measurement_missing.sum()),
            "missing_measurement_percent": round(float(measurement_missing.mean() * 100), 3),
            "non_numeric_measurement_count": int(group["measurement_non_numeric"].sum()),
            "non_finite_measurement_count": int(group["measurement_non_finite"].sum()),
            "median_interval_days": round(float(gaps.median()), 2) if len(gaps) else None,
            "minimum_interval_days": round(float(gaps.min()), 2) if len(gaps) else None,
            "maximum_interval_days": round(float(gaps.max()), 2) if len(gaps) else None,
            "first_observation_date": dated.min().strftime("%Y-%m-%d") if len(dated) else None,
            "last_observation_date": dated.max().strftime("%Y-%m-%d") if len(dated) else None,
        })

    result = pd.DataFrame(profiles)
    return result, selected


def _horizon_screen(selected):
    results = {}
    valid = selected.loc[selected["valid_measurement"] & selected["observation_date"].notna()]
    for months in HORIZONS:
        min_history = months
        candidate_pairs = 0
        eligible_wells = set()
        for key, group in valid.groupby("inferred_well_key", sort=False):
            dates = group["observation_date"].drop_duplicates().sort_values().tolist()
            if len(dates) < min_history:
                continue
            well_pairs = 0
            for origin_index in range(min_history - 1, len(dates)):
                origin = dates[origin_index]
                target = origin + pd.DateOffset(months=months)
                future_dates = dates[origin_index + 1:]
                if any(abs((observed - target).days) <= HORIZON_TOLERANCE_DAYS for observed in future_dates):
                    well_pairs += 1
            if well_pairs:
                eligible_wells.add(key)
                candidate_pairs += well_pairs
        results[f"{months}_month"] = {
            "minimum_prior_valid_observations": min_history,
            "target_date_tolerance_days": HORIZON_TOLERANCE_DAYS,
            "wells_with_at_least_one_eligible_pair": len(eligible_wells),
            "eligible_walk_forward_pairs": candidate_pairs,
        }
    return results


def audit_monthly_forecasting(frame):
    frame = frame.copy()
    frame.columns = frame.columns.astype("string").str.strip()
    required = {"Date", "Water Level", "Latitude", "Longitude", "Type of Well"}
    missing_columns = required.difference(frame.columns)
    if missing_columns:
        raise ValueError(f"Monthly dataset is missing required columns: {', '.join(sorted(missing_columns))}")

    frame["observation_date"] = pd.to_datetime(frame["Date"], format=DATE_FORMAT, errors="coerce")
    frame["numeric_water_level"], finite = _finite(frame["Water Level"])
    source_missing = frame["Water Level"].isna() | frame["Water Level"].astype("string").str.strip().eq("").fillna(False)
    frame["measurement_non_numeric"] = ~source_missing & frame["numeric_water_level"].isna()
    frame["measurement_non_finite"] = frame["numeric_water_level"].notna() & ~finite
    frame["valid_measurement"] = finite
    frame["Latitude"] = pd.to_numeric(frame["Latitude"], errors="coerce")
    frame["Longitude"] = pd.to_numeric(frame["Longitude"], errors="coerce")
    frame["Type of Well"] = _normal_text(frame["Type of Well"])

    wells, identified_records = _well_profiles(frame)
    identified_records = identified_records.copy()
    if not wells.empty:
        key_map = wells.set_index(["latitude", "longitude", "well_type"])["inferred_well_key"]
        identity_index = pd.MultiIndex.from_frame(
            identified_records[["Latitude", "Longitude", "Type of Well"]]
        )
        identified_records["inferred_well_key"] = key_map.reindex(identity_index).to_numpy()

    counts = wells["unique_valid_observation_dates"] if not wells.empty else pd.Series(dtype="int64")
    thresholds = {str(n): int((counts >= n).sum()) for n in (6, 12, 24, 36)}

    repeated_identity_groups = 0
    repeated_identity_records = 0
    multiple_admin_label_groups = 0
    admin_columns = [column for column in ("Agency", "Block", "Grampanchayat", "Village") if column in frame]
    if not wells.empty:
        composite_counts = identified_records.groupby("inferred_well_key", dropna=False).size()
        repeated_identity_groups = int((composite_counts > 1).sum())
        repeated_identity_records = int(composite_counts[composite_counts > 1].sum())
        normalized_admin = pd.DataFrame({column: _normal_text(identified_records[column]) for column in admin_columns})
        if admin_columns:
            signatures = normalized_admin.fillna("[MISSING]").agg("|".join, axis=1)
            variants = signatures.groupby(identified_records["inferred_well_key"]).nunique()
            multiple_admin_label_groups = int((variants > 1).sum())

    admin_identity_columns = [column for column in ("Agency", "Block", "Grampanchayat", "Village") if column in frame]
    coordinate_change_candidates = 0
    max_coordinate_variants = 0
    well_type_change_candidates = 0
    if admin_identity_columns:
        admin_key = pd.DataFrame({column: _normal_text(frame[column]) for column in admin_identity_columns}).fillna("[MISSING]").agg("|".join, axis=1)
        frame["administrative_candidate_key"] = admin_key
        eligible = frame.loc[frame["Latitude"].notna() & frame["Longitude"].notna()]
        coordinate_counts = eligible.groupby("administrative_candidate_key").apply(
            lambda group: group[["Latitude", "Longitude"]].drop_duplicates().shape[0], include_groups=False
        )
        coordinate_change_candidates = int((coordinate_counts > 1).sum())
        max_coordinate_variants = int(coordinate_counts.max()) if len(coordinate_counts) else 0
        type_counts = frame.groupby("administrative_candidate_key")["Type of Well"].nunique(dropna=True)
        well_type_change_candidates = int((type_counts > 1).sum())

    dates = frame["observation_date"].dropna().drop_duplicates().sort_values()
    date_gaps = dates.diff().dropna().dt.total_seconds().div(86400)
    well_counts = wells["unique_valid_observation_dates"] if not wells.empty else pd.Series(dtype="int64")
    summary = {
        "source_records": int(len(frame)),
        "valid_parsed_date_records": int(frame["observation_date"].notna().sum()),
        "invalid_date_records": int(frame["observation_date"].isna().sum()),
        "unique_observation_dates": int(len(dates)),
        "date_coverage": {
            "first": dates.min().strftime("%Y-%m-%d") if len(dates) else None,
            "last": dates.max().strftime("%Y-%m-%d") if len(dates) else None,
            "median_gap_between_network_dates_days": round(float(date_gaps.median()), 2) if len(date_gaps) else None,
            "maximum_gap_between_network_dates_days": round(float(date_gaps.max()), 2) if len(date_gaps) else None,
        },
        "well_identity": {
            "explicit_well_identifier_column": None,
            "inferred_well_count": int(len(wells)),
            "inferred_identity": "Exact numeric latitude + longitude + normalized Type of Well; not a source-issued well ID.",
            "records_without_coordinates_or_well_type": int(len(frame) - len(identified_records)),
            "coordinate_type_groups_with_multiple_source_records": repeated_identity_groups,
            "source_records_in_repeated_coordinate_type_groups": repeated_identity_records,
            "groups_with_multiple_administrative_labels_over_time": multiple_admin_label_groups,
            "administrative_labels": admin_columns,
        },
        "observation_counts": {
            "per_well_counts_use_unique_dates_with_finite_measurements": True,
            "valid_measurement_rows": int((frame["valid_measurement"] & frame["observation_date"].notna()).sum()),
            "wells_with_minimum_valid_observations": thresholds,
            "well_count_with_any_valid_measurement": int((well_counts > 0).sum()),
        },
        "intervals_days_per_well": {
            "basis": "Differences between consecutive unique dates with finite Water Level values, grouped by inferred well key.",
            "wells_with_at_least_two_valid_dates": int((well_counts >= 2).sum()),
            "distribution_of_per_well_median": {
                "median": round(float(wells["median_interval_days"].dropna().median()), 2) if not wells.empty and wells["median_interval_days"].notna().any() else None,
                "minimum": round(float(wells["median_interval_days"].dropna().min()), 2) if not wells.empty and wells["median_interval_days"].notna().any() else None,
                "maximum": round(float(wells["median_interval_days"].dropna().max()), 2) if not wells.empty and wells["median_interval_days"].notna().any() else None,
            },
            "distribution_of_per_well_minimum": {
                "median": round(float(wells["minimum_interval_days"].dropna().median()), 2) if not wells.empty and wells["minimum_interval_days"].notna().any() else None,
                "minimum": round(float(wells["minimum_interval_days"].dropna().min()), 2) if not wells.empty and wells["minimum_interval_days"].notna().any() else None,
                "maximum": round(float(wells["minimum_interval_days"].dropna().max()), 2) if not wells.empty and wells["minimum_interval_days"].notna().any() else None,
            },
            "distribution_of_per_well_maximum": {
                "median": round(float(wells["maximum_interval_days"].dropna().median()), 2) if not wells.empty and wells["maximum_interval_days"].notna().any() else None,
                "minimum": round(float(wells["maximum_interval_days"].dropna().min()), 2) if not wells.empty and wells["maximum_interval_days"].notna().any() else None,
                "maximum": round(float(wells["maximum_interval_days"].dropna().max()), 2) if not wells.empty and wells["maximum_interval_days"].notna().any() else None,
            },
        },
        "measurement_quality": {
            "blank_or_null_records": int(source_missing.sum()),
            "non_numeric_records": int(frame["measurement_non_numeric"].sum()),
            "non_finite_numeric_records": int(frame["measurement_non_finite"].sum()),
            "overall_missing_measurement_percent": round(float(source_missing.mean() * 100), 3) if len(frame) else 0.0,
        },
        "identity_changes": {
            "same_administrative_label_with_multiple_coordinate_pairs": coordinate_change_candidates,
            "maximum_coordinate_pairs_for_one_administrative_label": max_coordinate_variants,
            "same_administrative_label_with_multiple_well_types": well_type_change_candidates,
            "interpretation": "These are candidate identity changes based on non-unique administrative labels; without a source well ID they cannot prove a single well moved or changed type.",
        },
        "forecast_horizon_screen": _horizon_screen(identified_records),
        "limitations": [
            "The filename does not establish monthly sampling; intervals are calculated from observed dates.",
            "No explicit well identifier exists. Wells are inferred from exact coordinates and Type of Well; records without these fields are not assigned to a well.",
            "Water Level units and sign convention are not inferred from the source column.",
            "Six- and twelve-month pair counts are feasibility screens only, not model training, validation, or accuracy results.",
        ],
    }
    per_well = wells.sort_values(["unique_valid_observation_dates", "inferred_well_key"], ascending=[False, True]).reset_index(drop=True)
    return summary, per_well
