# Weather-aware truck routing (React + Django)

## Run locally
    cd backend && pip install -r requirements.txt && DEBUG=1 python manage.py runserver
    cd frontend && npm install && npm run dev      # http://localhost:5173

Tests: `cd backend && python -m unittest routing.test_risk`

## Deploy (Render)
New Web Service → this repo → runtime Docker. Set `SECRET_KEY`.

## How it works
OSRM routes → points every 10/25/50 mi → Open-Meteo forecast for each point's ETA hour → risk rules → ranking.

## Decisions and assumptions
- Ranking: No Travel miles, Severe miles, High miles, average risk, time. No Travel is added first for safety.
- Average risk is distance-weighted (Low 0 … No Travel 4).
- Wind is sustained 10 m speed, not gusts. Rain includes showers.
- ETA is OSRM car time × 1.15. Hours-of-service breaks are not modelled.
- If OSRM gives under 3 alternatives, extra routes are forced through side waypoints.

## Limitations
- Car routing profile: no truck height, weight or hazmat restrictions.
- Public OSRM and Nominatim servers are rate limited and meant for demos.
