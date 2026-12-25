# AquaPredict AI

Groundwater monitoring, decline analysis, prediction integration, and recharge planning for selected locations in Ajmer, Rajasthan (ENIGMA 2.0, Problem EN2-10).

## Current implementation

- Vue 3 and Vite dashboard with API-backed indicators, observation exploration, station mapping, and data-quality analysis.
- Flask REST API for source observations, monthly well registry, descriptive analysis, and prediction/recharge integration contracts.
- Deterministic inferred monthly well IDs with explicit identity review flags and isolated well histories.
- Monthly forecast feasibility audit in `docs/forecast-feasibility.md`.
- Prediction and recharge results remain pending until a validated model and required spatial data are integrated.

## Data

The original groundwater CSVs are intentionally excluded from Git. Download them to `data/raw/groundwater/` with the included PowerShell script:

```powershell
.\download_groundwater.ps1
```

The application expects these files:

- `rajasthan_gw_manual_monthly_2011_2024.csv`
- `rajasthan_gw_manual_quarterly_1991_2020.csv`
- `rajasthan_gw_manual_quarterly_2021_2025.csv`

The download script writes a manifest with transfer details. Verify the source data and its schema before using it; the application does not alter the original files.

## Run locally (Windows PowerShell)

Install backend dependencies into a virtual environment:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

Start the backend from the project root:

```powershell
.\.venv\Scripts\python.exe -m backend.app
```

In another terminal, install frontend packages and run Vite:

```powershell
Set-Location frontend
npm.cmd install
npm.cmd run dev -- --host 127.0.0.1
```

The default local URLs are `http://127.0.0.1:5000` (API) and the Vite URL printed in the terminal (usually `http://localhost:5173`).

## Tests and build

From the project root:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s backend\tests -v
cd frontend
npm.cmd run build
```

See `docs/model-integration.md` and `docs/well-registry.md` for the teammate model contract and inferred identity methodology. No model accuracy or predicted values are claimed by this project.
