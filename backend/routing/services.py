"""Geocoding (Nominatim), routing (OSRM) and forecasts (Open-Meteo)."""
import math
from datetime import timedelta

import requests

HEADERS = {"User-Agent": "weather-truck-routing/1.0"}
OSRM = "https://router.project-osrm.org/route/v1/driving/"
HOUR_FMT = "%Y-%m-%dT%H:00"


class UpstreamError(Exception):
    pass


def _get(url, params):
    try:
        response = requests.get(url, params=params, headers=HEADERS, timeout=30)
        response.raise_for_status()
        return response.json()
    except (requests.RequestException, ValueError) as exc:
        print("UPSTREAM:", exc, flush=True)
        raise UpstreamError("A map or weather service failed. Try again in a minute.") from exc

def geocode(query):
    hits = _get("https://nominatim.openstreetmap.org/search",
                {"q": query, "format": "json", "limit": 1})
    if not hits:
        raise ValueError(f"Could not find “{query}”. Add a city and state.")
    return float(hits[0]["lat"]), float(hits[0]["lon"])


def _osrm(points):
    path = ";".join(f"{lon},{lat}" for lat, lon in points)
    return _get(OSRM + path, {
        "overview": "full", "geometries": "geojson", "annotations": "distance,duration",
        "alternatives": "3" if len(points) == 2 else "false",
    }).get("routes", [])


def _same_road(a, b, best):
    """Similar length and same halfway point (about 0.2°) means a duplicate."""
    mid_a, mid_b = (r["geometry"]["coordinates"][len(r["geometry"]["coordinates"]) // 2] for r in (a, b))
    return abs(a["distance"] - b["distance"]) < best * 0.01 and math.dist(mid_a, mid_b) < 0.2


def three_routes(origin, dest):
    """OSRM often returns under 3 alternatives, so force extras through side points."""
    routes = _osrm([origin, dest])
    if not routes:
        raise ValueError("No drivable route between those places.")
    best = routes[0]["distance"]
    mid = ((origin[0] + dest[0]) / 2, (origin[1] + dest[1]) / 2)
    dlat, dlon = dest[0] - origin[0], dest[1] - origin[1]
    for k in (0.12, -0.12, 0.25, -0.25):
        if len(routes) >= 3:
            break
        try:
            extra = _osrm([origin, (mid[0] - dlon * k, mid[1] + dlat * k), dest])
        except UpstreamError:
            continue
        if extra and extra[0]["distance"] < best * 1.6 and not any(
            _same_road(extra[0], r, best) for r in routes
        ):
            routes.append(extra[0])
    return routes[:3]


def sample(route, spacing_miles, time_factor):
    """Points every N miles with elapsed truck hours, plus the destination."""
    coords = route["geometry"]["coordinates"]
    dist = [d for leg in route["legs"] for d in leg["annotation"]["distance"]]
    dur = [t for leg in route["legs"] for t in leg["annotation"]["duration"]]
    total = sum(dist)
    step = spacing_miles * 1609.344
    targets = [i * step for i in range(math.ceil(total / step))] + [total]
    points, i, done_m, done_s = [], 0, 0.0, 0.0
    for target in targets:
        while i < len(dist) - 1 and done_m + dist[i] < target:
            done_m += dist[i]
            done_s += dur[i]
            i += 1
        f = min(max((target - done_m) / (dist[i] or 1), 0), 1)
        (lon1, lat1), (lon2, lat2) = coords[i], coords[min(i + 1, len(coords) - 1)]
        points.append({
            "lat": lat1 + (lat2 - lat1) * f,
            "lon": lon1 + (lon2 - lon1) * f,
            "mile": target / 1609.344,
            "hours": (done_s + dur[i] * f) * time_factor / 3600,
        })
    return points


def forecasts(locations, start, end):
    """{(lat, lon): {hour: (wind mph, rain in/h, snow in/h)}}, fetched in batches."""
    unique = list(dict.fromkeys(locations))
    result = {}
    for n in range(0, len(unique), 100):
        batch = unique[n:n + 100]
        data = _get("https://api.open-meteo.com/v1/forecast", {
            "latitude": ",".join(str(p[0]) for p in batch),
            "longitude": ",".join(str(p[1]) for p in batch),
            "hourly": "wind_speed_10m,rain,showers,snowfall",
            "wind_speed_unit": "mph", "precipitation_unit": "inch",
            "start_hour": start.strftime(HOUR_FMT), "end_hour": end.strftime(HOUR_FMT),
        })
        for loc, item in zip(batch, data if isinstance(data, list) else [data]):
            h = item["hourly"]
            result[loc] = {
                t: (w or 0, (r or 0) + (s or 0), sn or 0)
                for t, w, r, s, sn in zip(h["time"], h["wind_speed_10m"], h["rain"],
                                          h["showers"], h["snowfall"])
            }
    return result


def hour_key(moment):
    """Precipitation is summed over the preceding hour, so round up."""
    if moment.minute or moment.second:
        moment += timedelta(hours=1)
    return moment.strftime(HOUR_FMT)
