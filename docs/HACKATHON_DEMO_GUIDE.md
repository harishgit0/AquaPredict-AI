# AquaPredict AI — Hackathon Demo Guide

**Project:** ENIGMA 2.0 · Problem EN2-10
**Pilot:** Ajmer district, Rajasthan

## Start the application

### Required local setup

- Windows PowerShell.
- Python environment at `.venv` with the packages in `backend/requirements.txt` (Flask, flask-cors, pandas). The verified project interpreter is Python 3.14.10.
- Node.js v26.13.1 and npm 11.20.0. Frontend packages are declared in `frontend/package-lock.json`; the current workspace already has `frontend/node_modules`.
- The three source CSVs in `data/raw/groundwater/`. The application reads these files and filters Ajmer from the source District field.
- No PostgreSQL, spatial library, XGBoost, or model provider is needed to run the dashboard.

### Commands tested in this workspace

Port 5000 and the default Vite port already had older processes running during verification, so these commands start the current code on 5001 and 5174. Use two PowerShell terminals.

**Terminal 1 — project root `D:\Projects\Aqual`:**

```powershell
$env:AQUAPREDICT_PORT = "5001"
.\.venv\Scripts\python.exe -m backend.app
```

**Terminal 2 — frontend:**

```powershell
Set-Location D:\Projects\Aqual\frontend
$env:AQUAPREDICT_API_TARGET = "http://127.0.0.1:5001"
npm.cmd run dev -- --host 127.0.0.1 --port 5174 --strictPort --bypass-lock
```

Open the dashboard at **http://127.0.0.1:5174/**. The API health URL is **http://127.0.0.1:5001/api/health**.

If this is a fresh session with no port conflicts, run Flask without setting `AQUAPREDICT_PORT` (default 5000), then run `npm.cmd run dev -- --host 127.0.0.1` from `frontend` (Vite default 5173; proxy default targets 5000). In PowerShell use `npm.cmd`; invoking `npm.ps1` is blocked by the machine's script policy. No policy change is needed.

If frontend dependencies are absent, install the locked packages with `npm.cmd ci` from `frontend`. If backend dependencies are absent, install `backend/requirements.txt` into the existing project environment. The current run was verified without installing packages.

## Four-to-five-minute demonstration

1. **Overview (40 seconds):** Point out the selected source, record count, mapped locations, date coverage, and valid numeric measurements. State that these are source-derived counts for Ajmer.
2. **Compare datasets (45 seconds):** Switch between monthly 2011–2024, quarterly 1991–2020, and quarterly 2021–2025. Show that the unit/cadence label changes. The latest date in the 2021–2025 file is currently 2024-05-01; the filename does not mean the file contains 2025 observations.
3. **Observed values and map (50 seconds):** Explain that each scatter point is one record; locations are not averaged and points are not joined into a synthetic continuous trajectory. Inspect a map marker. Quarterly points use source Station IDs; monthly points use inferred registry IDs and may be marked as requiring identity review.
4. **Explorer table and block filter (35 seconds):** Show the newest records first and filter by a block. Missing values are not filled. Monthly values have no verified unit; quarterly values come from the source meter field.
5. **Data quality and analysis (60 seconds):** Open the section, change the dataset, and explain missingness, duplicate candidates, coordinate range checks, IQR review flags, date gaps, and group summaries. Trends are descriptive raw-value slopes, not groundwater decline predictions. Flags do not delete records.
6. **Prediction (35 seconds):** Show that the XGBoost files load in the isolated audit environment and the embedded feature counts are H1 347 and H2 336. Then explain why the provider is disabled: exact preprocessing artifacts and a documented reference input/output are missing. H1 is the next recorded observation; H2 is the second-next, not a guaranteed monthly horizon. No forecast values are displayed.
7. **Recharge planner (35 seconds):** Present it as a preliminary evidence-planning framework. The manifest contains no acquired spatial datasets, so there is no suitability overlay, score, or site recommendation. Explain the three steps: establish observed monitoring context, validate required layers, then conduct field/engineering review.

## What the KPIs and charts mean

- **Ajmer observations:** Number of source rows after selecting Ajmer with the source District field. This is not the number of valid water-level measurements.
- **Mapped locations:** Quarterly source stations with valid coordinate ranges, or monthly inferred well candidates with coordinates. Monthly IDs are not official identifiers.
- **Observation period:** Earliest and latest successfully parsed dates for the selected Ajmer source. It describes file coverage, not a guaranteed regular sampling schedule.
- **Valid level values:** Values parsed as numeric and non-missing for the selected source. The monthly source unit/sign convention remains unspecified; quarterly values are labeled as metres from the source field.
- **Observed value chart:** Scatter plot of up to 1,500 latest valid observations returned by the API. It does not connect unrelated locations, aggregate site values, or display a fitted trend.
- **Station/well map:** Coordinates from the quarterly Station endpoint or monthly well registry, after numeric range checks. It is not an official district-boundary or recharge-suitability map. OpenStreetMap tiles require network access.
- **Quality summary:** Dataset-specific missing-value, duplicate candidate, measurement, coordinate, and date-coverage diagnostics. Statistical outlier flags identify review candidates; they do not certify bad data.
- **Group analysis:** Descriptive summaries by block or station. A raw-value slope requires at least three dated values in a group and is not a forecast or a scientifically confirmed decline classification.

## API reference

All routes are served by Flask. Routes return JSON for expected validation and availability errors they handle; unexpected internal errors may use Flask's standard error response. Prediction and recharge routes remain pending.

| Method and route | Purpose |
|---|---|
| `GET /api/health` | Process health and project name. |
| `GET /api/v1/summary` | Ajmer row, date, location, and numeric-value counts for each source dataset. |
| `GET /api/v1/observations?dataset=monthly&block=...&limit=...` | Most recent valid dated/numeric observations, optionally filtered by literal block text. Supported dataset IDs: `monthly`, `quarterly_1991_2020`, `quarterly_2021_2025`. |
| `GET /api/v1/stations?dataset=quarterly_2021_2025` | Quarterly source stations with valid latitude/longitude ranges. Monthly data has no Station field; its map uses the well registry instead. |
| `GET /api/v1/data-quality?dataset=all` | Missingness, duplicate candidates, measurement flags, coordinate checks, and date coverage. Select one dataset with the `dataset` parameter. |
| `GET /api/v1/analysis?dataset=monthly&group_by=Block&limit=100` | Descriptive group summaries. Monthly supports Block; quarterly supports Block or Station. |
| `GET /api/v1/wells?dataset=monthly&district=AJMER&status=inferred_unambiguous&limit=10000` | Inferred monthly well profiles. Optional status is `inferred_unambiguous` or `review_required`; `district=all` requests statewide profiles. |
| `GET /api/v1/wells/identity-status` | Registry-wide inferred, review-required, and unidentifiable row counts. |
| `GET /api/v1/wells/{well_id}/identity` | Inferred identity status, conflicts, coordinates, and source attribute variants. |
| `GET /api/v1/wells/{well_id}/observations?as_of_date=YYYY-MM-DD` | Source history for one registered well, optionally cutoff by date. |
| `POST /api/v1/predictions` | Validates the documented request contract. Returns `501 model_pending` while no provider is registered; it does not fabricate a forecast. |
| `POST /api/v1/recharge-assessment` | Returns `501 spatial_data_pending` until validated GIS layers are integrated. |

## ML status

The teammate's H1 and H2 v3 JSON files were loaded in the isolated Python 3.14.10 / XGBoost 3.4.1 audit environment. H1 contains 347 features and H2 336; their ordered feature names match their embedded JSON schemas. This is a deserialization/schema check only. The package does not contain the curated v3 data, split artifacts, fitted categorical encoder/vocabulary, exact target-free inference adapter, or a documented reference fixture. Inference has not been reproduced; neither model is registered with Flask. The documented H1/H2 targets are next and second-next recorded observations, not monthly calendar steps. See `docs/ml-integration-compatibility-report.md`.

## Recharge planner status

`data/raw/spatial/download_manifest.json` has an empty `downloaded_files` list and no validated spatial files are present. The inventory identifies candidate government/official sources but still has acquisition/metadata gates. The dashboard shows a preliminary planning framework and missing evidence inventory only. It does not calculate scores, rank parcels, or recommend construction locations. Hydrological sub-basin boundaries, if acquired later, must not be described as drainage lines.

## Data-quality limitations to disclose

- The application reads original NWIC/Rajasthan groundwater CSVs and does not edit them. Monthly and quarterly sources are analyzed separately.
- Monthly `Water Level` has no verified physical unit or sign convention in the provided data. Do not call it metres or interpret an increasing/decreasing raw value as drawdown without verifying semantics.
- The quarterly 2021–2025 file's observed coverage currently ends 2024-05-01.
- Monthly well identities are deterministic inferred coordinate/type keys. There is no official well ID; review-required records should not be presented as confirmed wells.
- Coordinate range checks do not prove positional accuracy or Ajmer boundary inclusion. The map does not show a validated district polygon.
- Date gaps show observed intervals, not missed scheduled visits. Outlier/duplicate flags are diagnostics and do not remove or correct rows.
- Descriptive slopes do not control for all seasonality, measurement conventions, or site changes and are not prediction results.
- External OSM map tiles may not render offline.

## Likely judge questions

**Are the forecasts live?** No. The model files load and their schemas are inspectable, but exact preprocessing and a genuine reference fixture are missing. The Flask provider remains unregistered and the API returns `model_pending`.

**What are 347 and 336?** The number of ordered input features embedded in the H1 and H2 Booster files. That does not prove we can recreate those feature values or generate reproducible inference.

**Does H1 mean one month and H2 two months?** No. H1 targets the next recorded observation; H2 targets the second-next recorded observation. Observation intervals are irregular.

**Are monthly values metres below ground?** The source does not establish a verified unit/sign convention in the application metadata. The dashboard labels the monthly unit unspecified. Quarterly source values are explicitly labeled metres.

**Does the map show recharge suitability?** No. It shows source monitoring locations with valid coordinate ranges. No validated recharge layers or suitability analysis are available.

**Can you recommend a recharge site?** No. We can demonstrate a planning framework and the evidence checklist. A site recommendation needs validated spatial layers, a documented method, and field/engineering review.

**Why are some observations flagged?** Duplicate candidates, IQR outliers, missing values, and coordinate/date issues are review indicators. The app preserves source rows and does not silently remove or correct them.

**Is this data real-time?** No. The interface reads the downloaded source CSVs. It is source-backed but not a live sensor feed.
