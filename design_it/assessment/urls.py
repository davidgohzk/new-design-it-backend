from django.urls import path

from . import views

urlpatterns = [
    path("api/assessments", views.AssessmentView.as_view()),
    path("api/cases/<str:case_id>/examples", views.example_list),
    path("api/cases/<str:case_id>/examples/<str:name>", views.example_detail),
]
