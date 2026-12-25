
from pathlib import Path
import math
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent

FILE = (
    ROOT / "data" / "raw"
    / "rajasthan_gw_manual_monthly_2011_2024.csv"
)

def distance_m(lat1, lon1, lat2, lon2):
    """Calculate approximate distance between coordinates in metres."""
    radius = 6371000

    lat1 = math.radians(lat1)
    lon1 = math.radians(lon1)
    lat2 = math.radians(lat2)
    lon2 = math.radians(lon2)

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1) * math.cos(lat2)
        * math.sin(dlon / 2) ** 2
    )

    return 2 * radius * math.asin(math.sqrt(a))


df = pd.read_csv(FILE, low_memory=False)
df.columns = df.columns.str.strip()

df["District"] = (
    df["District"].astype("string").str.strip().str.upper()
)
df = df[df["District"] == "AJMER"].copy()

df["Date"] = pd.to_datetime(
    df["Date"].astype("string").str.strip(),
    format="%d-%m-%Y",
    errors="coerce"
)

for col in ["Latitude", "Longitude", "Depth_bgl"]:
    df[col] = pd.to_numeric(df[col], errors="coerce")

for col in ["Type of Well", "Village", "Hyd_Formation"]:
    df[col] = df[col].astype("string").str.strip().str.upper()

missing = df[df["Type of Well"].isna()].copy()
known = df[df["Type of Well"].notna()].copy()

# Identify locations with no exact historical coordinate match.
known_coords = set(
    zip(known["Latitude"], known["Longitude"])
)

missing["Coordinate"] = list(
    zip(missing["Latitude"], missing["Longitude"])
)

unmatched = missing[
    ~missing["Coordinate"].isin(known_coords)
].copy()

# Create historical coordinate reference.
reference = (
    known.groupby(["Latitude", "Longitude"])
    .agg(
        well_types=("Type of Well", lambda x: ", ".join(sorted(x.unique()))),
        villages=("Village", lambda x: ", ".join(sorted(x.dropna().unique()))),
        formations=("Hyd_Formation", lambda x: ", ".join(sorted(x.dropna().unique()))),
        depths=("Depth_bgl", lambda x: ", ".join(
            map(str, sorted(x.dropna().unique()))
        ))
    )
    .reset_index()
)

print("\nAQUAPREDICT AI - NEARBY WELL MATCH AUDIT\n")
print("Unmatched records:", len(unmatched))

for _, row in unmatched.iterrows():

    candidates = []

    for _, ref in reference.iterrows():

        if pd.isna(row["Latitude"]) or pd.isna(row["Longitude"]):
            continue

        dist = distance_m(
            row["Latitude"],
            row["Longitude"],
            ref["Latitude"],
            ref["Longitude"]
        )

        candidates.append({
            "distance_m": dist,
            "latitude": ref["Latitude"],
            "longitude": ref["Longitude"],
            "well_types": ref["well_types"],
            "villages": ref["villages"],
            "formations": ref["formations"],
            "depths": ref["depths"]
        })

    candidates.sort(key=lambda x: x["distance_m"])

    print("\n" + "=" * 65)
    print("UNMATCHED RECORD")
    print("=" * 65)

    print("Village:", row["Village"])
    print("Date:", row["Date"].date())
    print("Coordinates:", row["Latitude"], row["Longitude"])
    print("Formation:", row["Hyd_Formation"])
    print("Depth_bgl:", row["Depth_bgl"])

    print("\nThree nearest historical locations:")

    for candidate in candidates[:3]:
        print(candidate)

print("\nNEARBY WELL MATCH AUDIT FINISHED")
