import json
from datetime import datetime, timedelta, timezone

from django.http import JsonResponse
from django.views.decorators.http import require_POST

from . import risk, services
from .weather import forecasts

TRUCK_TIME_FACTOR = 1.15  # OSRM times are for cars


def cell(lat, lon):
    return round(lat, 2), round(lon, 2)


def corridor(routes):
    """Cells on and beside every route. Long trips get bigger cells, never gaps."""
    for size in (0.4, 0.6, 0.8, 1.2, 1.6, 2.4, 3.2):
        cells = {
            (round(p["lat"] / size) + dy, round(p["lon"] / size) + dx)
            for route in routes for p in route["checkpoints"]
            for dy in (-1, 0, 1) for dx in (-1, 0, 1)
        }
        if len(cells) <= 400:
            break
    return size, [(round(y * size, 2), round(x * size, 2)) for y, x in sorted(cells)]


@require_POST
def plan(request):
    try:
        body = json.loads(request.body)
        depart = datetime.fromisoformat(body["departure"].replace("Z", "+00:00")).astimezone(timezone.utc)
        load = float(body["load"])
        spacing = int(body["spacing"])
        if spacing not in (10, 25, 50) or not 0 <= load <= 100_000:
            raise ValueError("Use 10, 25 or 50 miles and a load of 0–100,000 lb.")
        now = datetime.now(timezone.utc)
        if not now - timedelta(hours=1) <= depart <= now + timedelta(days=12):
            raise ValueError("Departure must be between now and 12 days ahead.")
        origin, dest = services.geocode(body["origin"]), services.geocode(body["destination"])

        routes = []
        for i, raw in enumerate(services.three_routes(origin, dest)):
            points = services.sample(raw, spacing, TRUCK_TIME_FACTOR)
            routes.append({
                "id": i,
                "miles": round(raw["distance"] / 1609.344, 1),
                "hours": round(points[-1]["hours"], 2),
                "checkpoints": points,
                "line": [[lat, lon] for lon, lat in raw["geometry"]["coordinates"][::5]]
                        + [list(dest)],
            })

        start = depart.replace(minute=0, second=0, microsecond=0)
        last_eta = depart + timedelta(hours=max(r["hours"] for r in routes))
        end = max(last_eta + timedelta(hours=1), start + timedelta(hours=49))
        if end > now + timedelta(days=15):
            raise ValueError("The trip ends beyond the available forecast.")

        size, grid = corridor(routes)
        points = [p for r in routes for p in r["checkpoints"]]
        weather = forecasts([cell(p["lat"], p["lon"]) for p in points] + grid, start, end)

        for r in routes:
            for p in r["checkpoints"]:
                eta = depart + timedelta(hours=p.pop("hours"))
                wind, rain, snow = weather[cell(p["lat"], p["lon"])][services.hour_key(eta)]
                p.update(eta=eta.isoformat(), wind=wind, rain=rain, snow=snow,
                         level=risk.classify(wind, rain, snow, load))
            r["summary"] = risk.summarize(r["checkpoints"])

        hours = [services.hour_key(start + timedelta(hours=h)) for h in range(49)]
        heat = [{"lat": c[0], "lon": c[1], "radius": size * 65_000,
                 "levels": [risk.classify(*weather[c][h], load) for h in hours]} for c in grid]
        best = min(routes, key=risk.rank_key)
        return JsonResponse({"routes": routes, "best": best["id"], "heat": heat,
                             "heatStart": start.isoformat()})
    except services.UpstreamError as exc:
        return JsonResponse({"error": str(exc)}, status=502)
    except (KeyError, TypeError, ValueError) as exc:
        return JsonResponse({"error": str(exc) or "Invalid request."}, status=400)
