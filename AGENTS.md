# AquaPredict AI - Project Instructions

## Project
ENIGMA 2.0 | Problem EN2-10

Groundwater-Level Decline Prediction & Aquifer Recharge Planning System.

Initial pilot: Selected locations in Ajmer, Rajasthan.
    
## Technology Stack
- Frontend: Vue.js 3
- Backend: Python Flask
- Database: PostgreSQL + PostGIS
- Maps: Leaflet
- Charts: Plotly
- Data processing: Pandas, GeoPandas
- ML: Scikit-learn or teammate's validated model

## Architecture
Vue.js frontend -> Flask REST APIs -> PostgreSQL/PostGIS and ML inference module.

## Development Rules
1. Build features incrementally.
2. Explain significant architectural decisions.
3. Do not invent datasets or measurements.
4. Never fabricate model accuracy.
5. Preserve original raw datasets.
6. Validate data before processing.
7. Prevent future-data leakage.
8. Clearly distinguish observed and predicted values.
9. Write reusable, maintainable code.
10. Add tests for important functionality.
11. Never silently overwrite existing files.
12. Ask before destructive operations.

## Team Responsibilities
Frontend and backend: Project owner.
AI/ML and model training: Teammate.

Build clear API contracts for ML integration.

## Working Style
- Inspect before modifying.
- Explain what will change.
- Implement one milestone at a time.
- Run relevant tests after implementation.
- Report changed files and test results.
- Do not claim unfinished features work.
