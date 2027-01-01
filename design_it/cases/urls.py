from django.urls import path

from . import views

urlpatterns = [
    path("", views.case_list),
    path("/<str:case_id>", views.case_detail),
]
