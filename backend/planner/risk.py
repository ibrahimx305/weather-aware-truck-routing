"""Weather risk classification for truck routing.

Pure functions with no I/O so the rules from the assessment spec can be
unit-tested in isolation.

Thresholds (per checkpoint):
    Wind mph:   Low <25 | Moderate 25-34 | High 35-44 | Severe 45-54 | No Travel >=55
    Rain in/hr: Low <0.10 | Moderate 0.10-0.25 | High 0.25-0.50 |
                Severe 0.50-1.00 | No Travel >1.00
    Snow in/hr: Low <0.5 | Moderate 0.5-1.0 | High 1.0-2.0 |
                Severe 2.0-3.0 | No Travel >3.0

Checkpoint risk is the worst of the three conditions, then load rules:
    - wind >= 55 mph                      -> No Travel for any load
    - 45-54 mph and load > 30,000 lb      -> No Travel
    - 35-44 mph and load > 40,000 lb      -> Severe (at minimum)

Band boundaries are lower-bound inclusive (e.g. exactly 25 mph is
Moderate, exactly 0.25 in/hr rain is High). For rain/snow the Severe
band includes its top value (1.00 in/hr rain / 3.0 in/hr snow) because
the spec defines No Travel as strictly greater than those values.
"""

from enum import IntEnum


class RiskLevel(IntEnum):
    LOW = 0
    MODERATE = 1
    HIGH = 2
    SEVERE = 3
    NO_TRAVEL = 4

    @property
    def label(self) -> str:
        return {
            RiskLevel.LOW: "Low",
            RiskLevel.MODERATE: "Moderate",
            RiskLevel.HIGH: "High",
            RiskLevel.SEVERE: "Severe",
            RiskLevel.NO_TRAVEL: "No Travel",
        }[self]


def classify_wind(wind_mph: float) -> RiskLevel:
    if wind_mph >= 55:
        return RiskLevel.NO_TRAVEL
    if wind_mph >= 45:
        return RiskLevel.SEVERE
    if wind_mph >= 35:
        return RiskLevel.HIGH
    if wind_mph >= 25:
        return RiskLevel.MODERATE
    return RiskLevel.LOW


def classify_rain(rain_in_per_hr: float) -> RiskLevel:
    if rain_in_per_hr > 1.00:
        return RiskLevel.NO_TRAVEL
    if rain_in_per_hr >= 0.50:
        return RiskLevel.SEVERE
    if rain_in_per_hr >= 0.25:
        return RiskLevel.HIGH
    if rain_in_per_hr >= 0.10:
        return RiskLevel.MODERATE
    return RiskLevel.LOW


def classify_snow(snow_in_per_hr: float) -> RiskLevel:
    if snow_in_per_hr > 3.0:
        return RiskLevel.NO_TRAVEL
    if snow_in_per_hr >= 2.0:
        return RiskLevel.SEVERE
    if snow_in_per_hr >= 1.0:
        return RiskLevel.HIGH
    if snow_in_per_hr >= 0.5:
        return RiskLevel.MODERATE
    return RiskLevel.LOW


def checkpoint_risk(
    wind_mph: float,
    rain_in_per_hr: float,
    snow_in_per_hr: float,
    load_weight_lb: float,
) -> RiskLevel:
    """Worst of the three conditions, adjusted by the load rules."""
    risk = max(
        classify_wind(wind_mph),
        classify_rain(rain_in_per_hr),
        classify_snow(snow_in_per_hr),
    )

    # Load rules (wind-driven). The >=55 mph rule is already covered by
    # classify_wind, but is spelled out here because the spec states it
    # as a load rule that applies to every load.
    if wind_mph >= 55:
        risk = RiskLevel.NO_TRAVEL
    elif wind_mph >= 45 and load_weight_lb > 30_000:
        risk = RiskLevel.NO_TRAVEL
    elif wind_mph >= 35 and load_weight_lb > 40_000:
        risk = max(risk, RiskLevel.SEVERE)

    return risk


def summarize_route(checkpoints: list[dict]) -> dict:
    """Aggregate miles per risk level and the mileage-weighted average risk.

    Each checkpoint dict must carry ``risk`` (RiskLevel) and
    ``segment_miles`` (miles this checkpoint represents, i.e. distance
    until the next checkpoint; the final checkpoint represents 0).
    """
    miles_by_level = {level: 0.0 for level in RiskLevel}
    weighted_total = 0.0
    total_miles = 0.0
    for cp in checkpoints:
        miles = cp["segment_miles"]
        miles_by_level[cp["risk"]] += miles
        weighted_total += int(cp["risk"]) * miles
        total_miles += miles

    return {
        "miles_by_risk": {
            level.label: round(miles, 1) for level, miles in miles_by_level.items()
        },
        "average_risk": round(weighted_total / total_miles, 3) if total_miles else 0.0,
        "worst_risk": max((cp["risk"] for cp in checkpoints), default=RiskLevel.LOW),
    }


def recommendation_key(route: dict) -> tuple:
    """Sort key implementing the spec's recommendation preference:

    1) fewest No Travel miles (counted as worse than Severe),
    2) fewest Severe miles,
    3) fewest High miles,
    4) lowest average risk,
    5) shortest travel time.
    """
    miles = route["summary"]["miles_by_risk"]
    return (
        miles["No Travel"],
        miles["Severe"],
        miles["High"],
        route["summary"]["average_risk"],
        route["duration_seconds"],
    )


def recommend_route(routes: list[dict]) -> int:
    """Return the index of the recommended route."""
    return min(range(len(routes)), key=lambda i: recommendation_key(routes[i]))
