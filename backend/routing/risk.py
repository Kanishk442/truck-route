"""Pure risk and recommendation rules."""
LEVELS = ["Low", "Moderate", "High", "Severe", "No Travel"]
HIGH, SEVERE, NO_TRAVEL = 2, 3, 4


def wind_level(mph, load_lb):
    if mph >= 55:
        return NO_TRAVEL
    if mph >= 45:
        return NO_TRAVEL if load_lb > 30_000 else SEVERE
    if mph >= 35:
        return SEVERE if load_lb > 40_000 else HIGH
    return 1 if mph >= 25 else 0


def rain_level(rate):
    if rate > 1.00:
        return NO_TRAVEL
    return sum(rate >= t for t in (0.10, 0.25, 0.50))


def snow_level(rate):
    if rate > 3.0:
        return NO_TRAVEL
    return sum(rate >= t for t in (0.5, 1.0, 2.0))


def classify(wind, rain, snow, load_lb):
    return max(wind_level(wind, load_lb), rain_level(rain), snow_level(snow))


def summarize(checkpoints):
    """Each checkpoint owns half the distance to each neighbour."""
    miles = [c["mile"] for c in checkpoints]
    by_level = [0.0] * len(LEVELS)
    for i, c in enumerate(checkpoints):
        start = miles[max(i - 1, 0)]
        end = miles[min(i + 1, len(miles) - 1)]
        by_level[c["level"]] += (end - start) / 2
    total = sum(by_level) or 1
    return {
        "milesByLevel": [round(m, 1) for m in by_level],
        "avgRisk": round(sum(i * m for i, m in enumerate(by_level)) / total, 3),
        "maxLevel": max(c["level"] for c in checkpoints),
    }


def rank_key(route):
    s = route["summary"]
    m = s["milesByLevel"]
    # No Travel is checked first: such a route must never beat a drivable one.
    return (m[NO_TRAVEL], m[SEVERE], m[HIGH], s["avgRisk"], route["hours"])
