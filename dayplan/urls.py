from django.urls import path

from . import views

urlpatterns = [
    path("day/", views.page, name="day_page"),
    path("api/day/plan/", views.plan, name="day_plan"),
]
