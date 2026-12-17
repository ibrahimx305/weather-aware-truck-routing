"""Unit tests for the risk rules, recommendation ordering and sampling.

Run with:  python manage.py test
"""

from datetime import datetime, timezone

from django.test import SimpleTestCase

from .risk import (
    RiskLevel,
    checkpoint_risk,
    classify_rain,
    classify_snow,
    classify_wind,
    recommend_route,
    summarize_route,
)
from .services import haversine_miles, sample_checkpoints


class WindClassificationTests(SimpleTestCase):
    def test_bands_and_boundaries(self):
        cases = [
            (0, RiskLevel.LOW),
            (24.9, RiskLevel.LOW),
            (25, RiskLevel.MODERATE),
            (34.9, RiskLevel.MODERATE),
            (35, RiskLevel.HIGH),
            (44.9, RiskLevel.HIGH),
            (45, RiskLevel.SEVERE),
            (54.9, RiskLevel.SEVERE),
            (55, RiskLevel.NO_TRAVEL),
            (80, RiskLevel.NO_TRAVEL),
        ]
        for mph, expected in cases:
            with self.subTest(mph=mph):
                self.assertEqual(classify_wind(mph), expected)


class RainClassificationTests(SimpleTestCase):
    def test_bands_and_boundaries(self):
        cases = [
            (0, RiskLevel.LOW),
            (0.09, RiskLevel.LOW),
            (0.10, RiskLevel.MODERATE),
            (0.24, RiskLevel.MODERATE),
            (0.25, RiskLevel.HIGH),
            (0.49, RiskLevel.HIGH),
            (0.50, RiskLevel.SEVERE),
            (1.00, RiskLevel.SEVERE),  # No Travel is strictly > 1.00
            (1.01, RiskLevel.NO_TRAVEL),
        ]
        for rate, expected in cases:
            with self.subTest(rate=rate):
                self.assertEqual(classify_rain(rate), expected)


class SnowClassificationTests(SimpleTestCase):
    def test_bands_and_boundaries(self):
        cases = [
            (0, RiskLevel.LOW),
            (0.4, RiskLevel.LOW),
            (0.5, RiskLevel.MODERATE),
            (0.9, RiskLevel.MODERATE),
            (1.0, RiskLevel.HIGH),
            (1.9, RiskLevel.HIGH),
            (2.0, RiskLevel.SEVERE),
            (3.0, RiskLevel.SEVERE),  # No Travel is strictly > 3.0
            (3.1, RiskLevel.NO_TRAVEL),
        ]
        for rate, expected in cases:
            with self.subTest(rate=rate):
                self.assertEqual(classify_snow(rate), expected)


class CheckpointRiskTests(SimpleTestCase):
    def test_worst_condition_wins(self):
        # Calm wind, moderate rain, severe snow -> Severe.
        self.assertEqual(
            checkpoint_risk(10, 0.15, 2.5, 20_000), RiskLevel.SEVERE
        )

    def test_no_travel_wind_any_load(self):
        self.assertEqual(
            checkpoint_risk(55, 0, 0, 0), RiskLevel.NO_TRAVEL
        )
        self.assertEqual(
            checkpoint_risk(70, 0, 0, 45_000), RiskLevel.NO_TRAVEL
        )

    def test_heavy_load_in_severe_wind_is_no_travel(self):
        self.assertEqual(
            checkpoint_risk(45, 0, 0, 30_001), RiskLevel.NO_TRAVEL
        )
        self.assertEqual(
            checkpoint_risk(54, 0, 0, 40_000), RiskLevel.NO_TRAVEL
        )

    def test_load_at_threshold_does_not_escalate(self):
        # Rule is strictly greater than 30,000 lb.
        self.assertEqual(
            checkpoint_risk(45, 0, 0, 30_000), RiskLevel.SEVERE
        )

    def test_very_heavy_load_in_high_wind_is_severe(self):
        self.assertEqual(
            checkpoint_risk(35, 0, 0, 40_001), RiskLevel.SEVERE
        )
        self.assertEqual(
            checkpoint_risk(44, 0, 0, 45_000), RiskLevel.SEVERE
        )

    def test_load_at_40000_does_not_escalate(self):
        self.assertEqual(
            checkpoint_risk(40, 0, 0, 40_000), RiskLevel.HIGH
        )

    def test_light_load_keeps_wind_band(self):
        self.assertEqual(
            checkpoint_risk(40, 0, 0, 10_000), RiskLevel.HIGH
        )
        self.assertEqual(
            checkpoint_risk(50, 0, 0, 10_000), RiskLevel.SEVERE
        )

    def test_load_rules_do_not_downgrade_worse_weather(self):
        # Severe rain stays Severe even with a light load in high wind.
        self.assertEqual(
            checkpoint_risk(40, 0.8, 0, 10_000), RiskLevel.SEVERE
        )


def make_route(no_travel, severe, high, average, duration):
    return {
        "duration_seconds": duration,
        "summary": {
            "miles_by_risk": {
                "Low": 0.0,
                "Moderate": 0.0,
                "High": high,
                "Severe": severe,
                "No Travel": no_travel,
            },
            "average_risk": average,
        },
    }


class RecommendationTests(SimpleTestCase):
    def test_no_travel_miles_beat_everything(self):
        routes = [
            make_route(no_travel=10, severe=0, high=0, average=0.1, duration=100),
            make_route(no_travel=0, severe=50, high=50, average=2.0, duration=999),
        ]
        self.assertEqual(recommend_route(routes), 1)

    def test_severe_then_high_then_average_then_time(self):
        routes = [
            make_route(0, severe=20, high=0, average=0.5, duration=100),
            make_route(0, severe=10, high=90, average=1.5, duration=999),
        ]
        self.assertEqual(recommend_route(routes), 1)

        routes = [
            make_route(0, severe=10, high=30, average=0.5, duration=100),
            make_route(0, severe=10, high=20, average=1.5, duration=999),
        ]
        self.assertEqual(recommend_route(routes), 1)

        routes = [
            make_route(0, severe=10, high=20, average=0.9, duration=100),
            make_route(0, severe=10, high=20, average=0.4, duration=999),
        ]
        self.assertEqual(recommend_route(routes), 1)

        routes = [
            make_route(0, severe=10, high=20, average=0.4, duration=500),
            make_route(0, severe=10, high=20, average=0.4, duration=300),
        ]
        self.assertEqual(recommend_route(routes), 1)


class SummaryTests(SimpleTestCase):
    def test_miles_and_weighted_average(self):
        checkpoints = [
            {"risk": RiskLevel.LOW, "segment_miles": 50},
            {"risk": RiskLevel.HIGH, "segment_miles": 25},
            {"risk": RiskLevel.SEVERE, "segment_miles": 25},
            {"risk": RiskLevel.LOW, "segment_miles": 0},
        ]
        summary = summarize_route(checkpoints)
        self.assertEqual(summary["miles_by_risk"]["Low"], 50)
        self.assertEqual(summary["miles_by_risk"]["High"], 25)
        self.assertEqual(summary["miles_by_risk"]["Severe"], 25)
        # (0*50 + 2*25 + 3*25) / 100 = 1.25
        self.assertEqual(summary["average_risk"], 1.25)
        self.assertEqual(summary["worst_risk"], RiskLevel.SEVERE)


class SamplingTests(SimpleTestCase):
    def test_haversine_known_distance(self):
        # Chicago -> St. Louis is roughly 262 miles straight-line.
        miles = haversine_miles(41.8781, -87.6298, 38.6270, -90.1994)
        self.assertAlmostEqual(miles, 262, delta=5)

    def test_checkpoints_spacing_and_eta(self):
        # Straight east-west line of ~100 miles at the equator-ish latitude.
        geometry = [[-90.0, 40.0], [-88.12, 40.0]]
        departure = datetime(2026, 12, 15, 8, 0, tzinfo=timezone.utc)
        checkpoints = sample_checkpoints(
            geometry,
            route_distance_miles=100.0,
            duration_seconds=7200,  # 2 hours
            departure=departure,
            interval_miles=25,
        )
        distances = [cp["distance_miles"] for cp in checkpoints]
        self.assertEqual(distances, [0.0, 25.0, 50.0, 75.0, 100.0])
        self.assertEqual(checkpoints[0]["eta"], departure)
        self.assertEqual(
            checkpoints[-1]["eta"].hour, 10  # departure + 2h
        )
        segments = [cp["segment_miles"] for cp in checkpoints]
        self.assertEqual(segments, [25.0, 25.0, 25.0, 25.0, 0.0])
