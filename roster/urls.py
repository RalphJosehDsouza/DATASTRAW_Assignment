from django.db import DatabaseError, connection
from django.contrib import admin
from django.http import JsonResponse
from django.urls import path
from django.views.decorators.http import require_GET

from .probe import probe
from . import publication
from .repair_views import gap_candidates, preview_edit, save_edit
from .workspace import workspace, generate


@require_GET
def health(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except DatabaseError:
        return JsonResponse({"database": "unavailable"}, status=503)
    return JsonResponse({"database": "ready"})


urlpatterns = [
    path("roster/", workspace, name="roster-dashboard"),
    path("rosters/<int:pk>/validate", publication.validate, name="validate-roster"),
    path("rosters/<int:pk>/publish", publication.publish, name="publish-roster"),
    path("rosters/<int:pk>/reopen", publication.reopen, name="reopen-roster"),
    path("rosters/<int:pk>/gaps/<int:gap_id>/candidates", gap_candidates, name="gap-candidates"),
    path("rosters/<int:pk>/preview", preview_edit, name="preview-edit"),
    path("rosters/<int:pk>/edit", save_edit, name="save-edit"),
    path("", workspace), path("rosters/generate", generate), path("admin/", admin.site.urls),
    path("health/", health), path("ops/solver-probe/", probe),
]
