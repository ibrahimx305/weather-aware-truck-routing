from django.conf import settings
from django.http import FileResponse, Http404
from django.urls import include, path, re_path


def serve_spa(request):
    """Serve the built React index.html for non-API routes (single-service
    deployment). Returns 404 in API-only mode (no frontend build)."""
    index = settings.FRONTEND_DIST / "index.html"
    if not index.exists():
        raise Http404("Frontend build not found; API is under /api/.")
    return FileResponse(open(index, "rb"), content_type="text/html")


urlpatterns = [
    path("api/", include("planner.urls")),
    re_path(r"^(?!api/).*$", serve_spa),
]
