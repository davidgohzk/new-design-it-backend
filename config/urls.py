from django.urls import include, path

from design_it.core import health

urlpatterns = [
    path("", health.root),
    path("health", health.health),
    path("health/upstream", health.upstream),
    path("api/cases", include("design_it.cases.urls")),
    path("", include("design_it.assessment.urls")),
]

handler404 = "design_it.core.errors.not_found"
handler500 = "design_it.core.errors.server_error"
