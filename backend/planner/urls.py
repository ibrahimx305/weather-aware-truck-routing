from django.urls import path

from .views import AnalyzeRoutesView, GeocodeView, HeatmapView

urlpatterns = [
    path("routes/analyze/", AnalyzeRoutesView.as_view(), name="analyze-routes"),
    path("weather/heatmap/", HeatmapView.as_view(), name="weather-heatmap"),
    path("geocode/", GeocodeView.as_view(), name="geocode"),
]
