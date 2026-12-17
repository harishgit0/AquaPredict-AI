from hashlib import sha256
import json
import math
from pathlib import Path

import pandas as pd

from backend.forecast_feasibility import DATE_FORMAT, MONTHLY_FILENAME


CORE_FIELDS = ("Latitude", "Longitude", "Type of Well")
ADMIN_FIELDS = ("STATE", "District", "Block", "Grampanchayat", "Village", "Agency")
SOURCE_ATTRIBUTE_FIELDS = (
    "STATE", "District", "Block", "Grampanchayat", "Village", "Hyd_Formation",
    "Latitude", "Longitude", "RL (m)", "Depth_bgl", "Aquifer Type", "Type of Well", "Agency",
)


def _normalized_text(value):
    if pd.isna(value):
        return None
    normalized = str(value).strip().upper()
    return normalized or None


def _json_value(value):
    if pd.isna(value):
        return None
    if hasattr(value, "item"):
        value = value.item()
    if isinstance(value, (int, float)) and not math.isfinite(float(value)):
        return None
    return value


def _well_id(latitude, longitude, well_type):
    identity = json.dumps(
        [float(latitude).hex(), float(longitude).hex(), well_type],
        ensure_ascii=True,
        separators=(",", ":"),
    )
    return "mwell_" + sha256(identity.encode("utf-8")).hexdigest()[:24]


class MonthlyWellRegistry:
    def __init__(self, source_frame):
        source = source_frame.copy()
        source.columns = source.columns.astype("string").str.strip()
        self.source_columns = list(source.columns)
        source["_source_row"] = source.index + 2
        source["observation_date"] = pd.to_datetime(source.get("Date"), format=DATE_FORMAT, errors="coerce")
        source["_latitude"] = pd.to_numeric(source.get("Latitude"), errors="coerce")
        source["_longitude"] = pd.to_numeric(source.get("Longitude"), errors="coerce")
        source["_well_type"] = source.get("Type of Well", pd.Series(index=source.index, dtype="object")).map(_normalized_text)
        valid_coordinates = (
            source["_latitude"].notna()
            & source["_longitude"].notna()
            & source["_latitude"].between(-90, 90)
            & source["_longitude"].between(-180, 180)
        )
        eligible = valid_coordinates & source["_well_type"].notna()

        identities = source.loc[eligible, ["_latitude", "_longitude", "_well_type"]].drop_duplicates()
        identities["well_id"] = [
            _well_id(lat, lon, well_type)
            for lat, lon, well_type in identities.itertuples(index=False, name=None)
        ]
        source = source.join(
            identities.set_index(["_latitude", "_longitude", "_well_type"]),
            on=["_latitude", "_longitude", "_well_type"],
        )
        self.frame = source
        self.profiles = self._build_profiles()
        self.invalid_identity_record_count = int((~eligible).sum())

    def _build_profiles(self):
        valid = self.frame.dropna(subset=["well_id"]).copy()
        if valid.empty:
            return {}

        coordinate_key = list(zip(valid["_latitude"], valid["_longitude"]))
        valid["_coordinate_key"] = coordinate_key
        type_counts = valid.groupby("_coordinate_key")["well_id"].nunique()
        colliding_coordinates = set(type_counts[type_counts > 1].index)

        admin_fields = [field for field in ADMIN_FIELDS if field in valid]
        normalized_admin = pd.DataFrame(
            {field: valid[field].map(_normalized_text) for field in admin_fields}, index=valid.index
        )
        has_admin_identity = normalized_admin[[field for field in ("District", "Block", "Village") if field in normalized_admin]].notna().all(axis=1)
        admin_key = normalized_admin.fillna("[MISSING]").agg("|".join, axis=1)
        valid["_admin_key"] = admin_key.where(has_admin_identity)

        coordinate_change_ids = set()
        coordinate_ambiguous_ids = set()
        well_type_change_ids = set()
        well_type_ambiguous_ids = set()
        admin_groups = valid.dropna(subset=["_admin_key", "observation_date"])
        if not admin_groups.empty:
            coordinate_counts = admin_groups.groupby("_admin_key")["_coordinate_key"].nunique()
            multi_coordinates = set(coordinate_counts[coordinate_counts > 1].index)
            daily_coordinate_counts = admin_groups.groupby(["_admin_key", "observation_date"])["_coordinate_key"].nunique()
            max_daily_coordinates = daily_coordinate_counts.groupby(level=0).max()
            changed = set(max_daily_coordinates[(max_daily_coordinates.index.isin(multi_coordinates)) & (max_daily_coordinates == 1)].index)
            simultaneous = set(max_daily_coordinates[(max_daily_coordinates.index.isin(multi_coordinates)) & (max_daily_coordinates > 1)].index)
            coordinate_change_ids = set(admin_groups.loc[admin_groups["_admin_key"].isin(changed), "well_id"])
            coordinate_ambiguous_ids = set(admin_groups.loc[admin_groups["_admin_key"].isin(simultaneous), "well_id"])

            type_counts = admin_groups.groupby("_admin_key")["_well_type"].nunique()
            multiple_types = set(type_counts[type_counts > 1].index)
            daily_type_counts = admin_groups.groupby(["_admin_key", "observation_date"])["_well_type"].nunique()
            max_daily_types = daily_type_counts.groupby(level=0).max()
            type_changes = set(max_daily_types[(max_daily_types.index.isin(multiple_types)) & (max_daily_types == 1)].index)
            type_collisions = set(max_daily_types[(max_daily_types.index.isin(multiple_types)) & (max_daily_types > 1)].index)
            well_type_change_ids = set(admin_groups.loc[admin_groups["_admin_key"].isin(type_changes), "well_id"])
            well_type_ambiguous_ids = set(admin_groups.loc[admin_groups["_admin_key"].isin(type_collisions), "well_id"])

        duplicate_dates = valid.dropna(subset=["observation_date"]).groupby(["well_id", "observation_date"]).size()
        duplicate_wells = set(duplicate_dates[duplicate_dates > 1].index.get_level_values("well_id"))
        profiles = {}

        for well_id, group in valid.groupby("well_id", sort=False):
            first = group.iloc[0]
            variants = {}
            for field in self.source_columns:
                values = []
                for value in group[field].tolist():
                    value = _json_value(value)
                    if value is not None and value not in values:
                        values.append(value)
                variants[field] = values

            conflicts = []
            profile_admin_fields = [field for field in ADMIN_FIELDS if field in group]
            if group[profile_admin_fields].apply(lambda column: column.map(_normalized_text).nunique(dropna=True)).gt(1).any():
                conflicts.append("source_administrative_labels_vary")
            if (float(first["_latitude"]), float(first["_longitude"])) in colliding_coordinates:
                conflicts.append("coordinate_collision_with_other_well_type")
            if well_id in coordinate_change_ids:
                conflicts.append("possible_coordinate_change_under_admin_label")
            if well_id in coordinate_ambiguous_ids:
                conflicts.append("multiple_coordinate_wells_share_admin_label_on_same_date")
            if well_id in well_type_change_ids:
                conflicts.append("possible_well_type_change_under_admin_label")
            if well_id in well_type_ambiguous_ids:
                conflicts.append("multiple_well_types_share_admin_label_on_same_date")
            if well_id in duplicate_wells:
                conflicts.append("multiple_source_rows_for_same_date")

            profiles[well_id] = {
                "well_id": well_id,
                "official_well_id": None,
                "identity_kind": "inferred_coordinate_type_id",
                "identity_status": "review_required" if conflicts else "inferred_unambiguous",
                "identity_confidence": "ambiguous" if conflicts else "provisional",
                "identity_conflicts": conflicts,
                "latitude": float(first["_latitude"]),
                "longitude": float(first["_longitude"]),
                "well_type": first["_well_type"],
                "source_record_count": int(len(group)),
                "source_attribute_variants": variants,
            }
        return profiles

    def list_wells(self, district="AJMER", status=None, limit=5000):
        result = []
        normalized_district = _normalized_text(district) if district else None
        for profile in self.profiles.values():
            district_values = profile["source_attribute_variants"].get("District", [])
            if normalized_district and not any(_normalized_text(value) == normalized_district for value in district_values):
                continue
            if status and profile["identity_status"] != status:
                continue
            result.append(profile)
        result.sort(key=lambda item: item["well_id"])
        return result[:limit], len(result)

    def get_well(self, well_id):
        return self.profiles.get(well_id)

    def history(self, well_id, as_of_date=None):
        if well_id not in self.profiles:
            return None
        history = self.frame.loc[self.frame["well_id"].eq(well_id)].copy()
        if as_of_date:
            history = history.loc[history["observation_date"] <= pd.Timestamp(as_of_date)]
        history = history.sort_values(["observation_date", "_source_row"], na_position="last")
        records = []
        for _, row in history.iterrows():
            raw = {field: _json_value(row[field]) for field in self.source_columns}
            date_value = row["observation_date"]
            raw.update({
                "source_row": int(row["_source_row"]),
                "observation_date": date_value.strftime("%Y-%m-%d") if pd.notna(date_value) else None,
                "water_level": _json_value(row.get("Water Level")),
            })
            records.append(raw)
        return records

    def summary(self):
        return {
            "dataset": "monthly",
            "official_well_id_column": None,
            "inferred_wells": len(self.profiles),
            "review_required": sum(profile["identity_status"] == "review_required" for profile in self.profiles.values()),
            "inferred_unambiguous": sum(profile["identity_status"] == "inferred_unambiguous" for profile in self.profiles.values()),
            "records_without_valid_identity": self.invalid_identity_record_count,
        }


def load_registry(source_path: Path):
    frame = pd.read_csv(source_path, low_memory=False)
    return MonthlyWellRegistry(frame)
