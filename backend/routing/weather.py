"""Cached Open-Meteo forecasts, so repeat searches don't hit the rate limit."""
import threading
import time
from datetime import timedelta

import requests

from .services import HEADERS, HOUR_FMT, UpstreamError

URL = "https://api.open-meteo.com/v1/forecast"
FRESH = 60 * 60       # reuse a forecast for 1 hour
STALE = 6 * 60 * 60   # older copy used only if Open-Meteo refuses
GRID = 0.2            # degrees; nearby points share one forecast
MAX_ENTRIES = 1500    # keeps memory small on Render
BATCH = 100

_cache = {}           # point -> (fetched_at, {hour: (wind, rain, snow)})
_lock = threading.Lock()


def _snap(location):
    return tuple(round(round(v / GRID) * GRID, 2) for v in location)


def _usable(point, first, last, max_age):
    entry = _cache.get(point)
    return bool(entry) and time.time() - entry[0] < max_age and first in entry[1] and last in entry[1]


def _fetch(points, start, end):
    try:
        response = requests.get(URL, headers=HEADERS, timeout=30, params={
            "latitude": ",".join(str(p[0]) for p in points),
            "longitude": ",".join(str(p[1]) for p in points),
            "hourly": "wind_speed_10m,rain,showers,snowfall",
            "wind_speed_unit": "mph", "precipitation_unit": "inch",
            "start_hour": start.strftime(HOUR_FMT), "end_hour": end.strftime(HOUR_FMT),
        })
        if not response.ok:
            print(f"UPSTREAM: {response.status_code} {response.text[:200]}", flush=True)
        response.raise_for_status()
        data = response.json()
    except (requests.RequestException, ValueError) as exc:
        raise UpstreamError("The weather service is busy. Try again in a few minutes.") from exc

    now = time.time()
    for point, item in zip(points, data if isinstance(data, list) else [data]):
        h = item["hourly"]
        _cache[point] = (now, {
            t: (w or 0, (r or 0) + (s or 0), sn or 0)
            for t, w, r, s, sn in zip(h["time"], h["wind_speed_10m"], h["rain"],
                                      h["showers"], h["snowfall"])
        })


def forecasts(locations, start, end):
    """{(lat, lon): {hour: (wind mph, rain in/h, snow in/h)}}, same as before."""
    first, last = start.strftime(HOUR_FMT), end.strftime(HOUR_FMT)
    points = {loc: _snap(loc) for loc in locations}
    # Fetch whole days (at least 4), so later searches can reuse them.
    day_start = start.replace(hour=0, minute=0, second=0, microsecond=0)
    day_end = max(end.replace(hour=23), day_start + timedelta(days=3, hours=23))

    with _lock:
        missing = [p for p in dict.fromkeys(points.values()) if not _usable(p, first, last, FRESH)]
        for n in range(0, len(missing), BATCH):
            batch = missing[n:n + BATCH]
            try:
                _fetch(batch, day_start, day_end)
            except UpstreamError:
                if not all(_usable(p, first, last, STALE) for p in batch):
                    raise
        result = {loc: _cache[p][1] for loc, p in points.items()}
        while len(_cache) > MAX_ENTRIES:
            del _cache[min(_cache, key=lambda k: _cache[k][0])]
    return result
