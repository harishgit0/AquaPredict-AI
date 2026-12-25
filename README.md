# AquaPredict AI

AquaPredict AI is a web-based groundwater monitoring and analysis platform developed for **ENIGMA 2.0 – Problem EN2-10: Groundwater-Level Decline Prediction & Aquifer Recharge Planner**. The initial pilot focuses on **Ajmer district, Rajasthan**.

## Live Application

- **Dashboard:** https://aquapredict-ai-six.vercel.app
- **Backend API:** https://aquapredict-ai-xf3j.onrender.com
- **API health:** https://aquapredict-ai-xf3j.onrender.com/api/health

## Features

- Groundwater dashboard with dataset selection and summary indicators.
- Historical groundwater observations across monthly and quarterly datasets.
- Groundwater trend visualisation.
- Monitoring-station and well mapping with Leaflet.
- Block-based filtering and observation exploration.
- Data-quality analysis, including missing values, duplicate records, outlier review flags, coordinate checks, and date coverage.
- Block- and station-level descriptive analysis.
- Monthly monitoring-well registry with deterministic inferred well IDs and identity-review flags.
- Flask REST API serving the dashboard data.

## Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | Vue.js 3, Vite, JavaScript, Chart.js |
| Maps | Leaflet |
| API | Python, Flask, Flask-CORS |
| Data processing | Pandas |
| Backend deployment | Render, Gunicorn |
| Frontend deployment | Vercel |
| Version control | Git, GitHub |

## Groundwater Data

The application uses three groundwater datasets for Rajasthan, filtered to Ajmer for the pilot dashboard:

- `rajasthan_gw_manual_monthly_2011_2024.csv`
- `rajasthan_gw_manual_quarterly_1991_2020.csv`
- `rajasthan_gw_manual_quarterly_2021_2025.csv`

The source CSV files are stored in `data/raw/groundwater/`. The repository also includes `download_manifest.json` with dataset download details.

## Run Locally

### 1. Backend

From the repository root, create a virtual environment and install dependencies:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

Start the Flask API:

```powershell
.\.venv\Scripts\python.exe -m backend.app
```

The backend runs at `http://127.0.0.1:5000` by default.

### 2. Frontend

Open another terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open the Vite development URL shown in the terminal.

## API Endpoints

| Endpoint | Purpose |
|---|---|
| `GET /api/health` | Backend health check |
| `GET /api/v1/summary` | Dataset summary statistics |
| `GET /api/v1/observations` | Groundwater observations |
| `GET /api/v1/stations` | Monitoring station data |
| `GET /api/v1/data-quality` | Dataset quality indicators |
| `GET /api/v1/analysis` | Block- and station-level analysis |
| `GET /api/v1/wells` | Monthly monitoring-well registry |

## Deployment

The production application uses the following architecture:

- **Vercel** hosts the Vue.js frontend.
- **Render** hosts the Flask API.
- Vercel rewrites `/api/*` requests to the Render backend, allowing the frontend to use relative API paths.

## Run Tests and Build

From the repository root:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s backend\tests -v
cd frontend
npm run build
```

## Project Documentation

Additional implementation details and methodology are available in the `docs/` directory, including:

- `docs/model-integration.md`
- `docs/well-registry.md`
- `docs/recharge-data-inventory.md`
- `docs/recharge-methodology-proposal.md`
- `docs/spatial-data-validation-report.md`
