"""API views: route analysis, heatmap weather, geocode suggestions."""

from datetime import datetime, timedelta, timezone

from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from . import services
from .risk import RiskLevel, checkpoint_risk, recommend_route, summarize_route


class AnalyzeRequestSerializer(serializers.Serializer):
    origin = serializers.CharField(max_length=200)
    destination = serializers.CharField(max_length=200)
    departure_time = serializers.DateTimeField()
    load_weight_lb = serializers.FloatField(min_value=0, max_value=200_000)
    checkpoint_interval_miles = serializers.ChoiceField(choices=[10, 25, 50])


class AnalyzeRoutesView(APIView):
    """POST /api/routes/analyze/

    Geocodes origin/destination, fetches up to 3 OSRM route alternatives,
    samples checkpoints along each route, looks up the forecast at each
    checkpoint's ETA, classifies weather risk (including load rules),
    aggregates miles per risk level and recommends the best route.
    """

    def post(self, request):
        serializer = AnalyzeRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        departure = data["departure_time"]
        if departure.tzinfo is None:
            departure = departure.replace(tzinfo=timezone.utc)
        departure = departure.astimezone(timezone.utc)

        try:
            origin = services.geocode_one(data["origin"])
            destination = services.geocode_one(data["destination"])
            raw_routes = services.fetch_routes(origin, destination)

            # Sample checkpoints for every route first so all weather
            # lookups can go out in batched multi-location requests.
            route_checkpoints = [
                services.sample_checkpoints(
                    route["geometry"],
                    route["distance_miles"],
                    route["duration_seconds"],
                    departure,
                    data["checkpoint_interval_miles"],
                )
                for route in raw_routes
            ]
            all_points = [
                (cp["lat"], cp["lng"])
                for checkpoints in route_checkpoints
                for cp in checkpoints
            ]
            forecasts = services.fetch_weather(all_points)
        except services.UpstreamError as exc:
            return Response(
                {"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY
            )

        forecast_iter = iter(forecasts)
        routes = []
        for index, (route, checkpoints) in enumerate(
            zip(raw_routes, route_checkpoints)
        ):
            enriched = []
            for cp in checkpoints:
                weather = services.weather_at(next(forecast_iter), cp["eta"])
                risk = checkpoint_risk(
                    weather["wind_mph"],
                    weather["rain_in_hr"],
                    weather["snow_in_hr"],
                    data["load_weight_lb"],
                )
                enriched.append(
                    {
                        **cp,
                        "risk": risk,
                        "wind_mph": round(weather["wind_mph"], 1),
                        "gust_mph": round(weather["gust_mph"], 1),
                        "rain_in_hr": round(weather["rain_in_hr"], 3),
                        "snow_in_hr": round(weather["snow_in_hr"], 3),
                    }
                )

            summary = summarize_route(enriched)
            routes.append(
                {
                    "id": index,
                    "distance_miles": round(route["distance_miles"], 1),
                    "duration_seconds": round(route["duration_seconds"]),
                    "eta": (
                        departure + timedelta(seconds=route["duration_seconds"])
                    ).isoformat(),
                    # Leaflet wants [lat, lng]; OSRM geometry is [lng, lat].
                    "geometry": [[lat, lng] for lng, lat in route["geometry"]],
                    "checkpoints": [
                        {
                            "lat": cp["lat"],
                            "lng": cp["lng"],
                            "distance_miles": cp["distance_miles"],
                            "segment_miles": cp["segment_miles"],
                            "eta": cp["eta"].isoformat(),
                            "risk": cp["risk"].label,
                            "risk_value": int(cp["risk"]),
                            "wind_mph": cp["wind_mph"],
                            "gust_mph": cp["gust_mph"],
                            "rain_in_hr": cp["rain_in_hr"],
                            "snow_in_hr": cp["snow_in_hr"],
                        }
                        for cp in enriched
                    ],
                    "summary": {
                        "miles_by_risk": summary["miles_by_risk"],
                        "average_risk": summary["average_risk"],
                        "worst_risk": summary["worst_risk"].label,
                    },
                }
            )

        recommended = recommend_route(routes)
        for route in routes:
            route["recommended"] = route["id"] == recommended

        return Response(
            {
                "origin": origin,
                "destination": destination,
                "departure_time": departure.isoformat(),
                "load_weight_lb": data["load_weight_lb"],
                "checkpoint_interval_miles": data["checkpoint_interval_miles"],
                "routes": routes,
                "recommended_route_id": recommended,
            }
        )


class HeatmapView(APIView):
    """GET /api/weather/heatmap/?points=lat,lng;lat,lng&departure=ISO&hour_offset=0..48

    Returns weather risk intensity for corridor grid points at
    departure + hour_offset, for the map heatmap + forecast slider.
    Intensity is the risk level normalised to 0..1.
    """

    MAX_POINTS = 300

    def get(self, request):
        raw_points = request.query_params.get("points", "")
        try:
            points = [
                tuple(float(v) for v in pair.split(","))
                for pair in raw_points.split(";")
                if pair.strip()
            ]
            hour_offset = float(request.query_params.get("hour_offset", 0))
            departure = datetime.fromisoformat(
                request.query_params["departure"].replace("Z", "+00:00")
            )
            load_weight_lb = float(request.query_params.get("load_weight_lb", 0))
        except (ValueError, KeyError):
            return Response(
                {"detail": "points, departure and hour_offset are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not points or len(points) > self.MAX_POINTS:
            return Response(
                {"detail": f"Provide 1-{self.MAX_POINTS} points."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if departure.tzinfo is None:
            departure = departure.replace(tzinfo=timezone.utc)
        when = departure.astimezone(timezone.utc) + timedelta(hours=hour_offset)

        try:
            forecasts = services.fetch_weather(points)
        except services.UpstreamError as exc:
            return Response(
                {"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY
            )

        cells = []
        for (lat, lng), forecast in zip(points, forecasts):
            weather = services.weather_at(forecast, when)
            risk = checkpoint_risk(
                weather["wind_mph"],
                weather["rain_in_hr"],
                weather["snow_in_hr"],
                load_weight_lb,
            )
            # Continuous severity (0..1) so the heatmap/slider shows
            # gradual change, alongside the discrete risk level.
            severity = min(
                1.0,
                max(
                    weather["wind_mph"] / 55,
                    weather["rain_in_hr"] / 1.0,
                    weather["snow_in_hr"] / 3.0,
                ),
            )
            cells.append(
                {
                    "lat": lat,
                    "lng": lng,
                    "risk": risk.label,
                    "risk_value": int(risk),
                    "intensity": round(severity, 3),
                    "wind_mph": round(weather["wind_mph"], 1),
                    "rain_in_hr": round(weather["rain_in_hr"], 3),
                    "snow_in_hr": round(weather["snow_in_hr"], 3),
                }
            )

        return Response({"valid_at": when.isoformat(), "cells": cells})


class GeocodeView(APIView):
    """GET /api/geocode/?q=Chicago — place suggestions for the form."""

    def get(self, request):
        query = request.query_params.get("q", "").strip()
        if len(query) < 3:
            return Response({"results": []})
        try:
            results = services.geocode(query, limit=5)
        except services.UpstreamError as exc:
            return Response(
                {"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY
            )
        return Response({"results": results})
