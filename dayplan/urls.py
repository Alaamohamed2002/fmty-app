from django.urls import path

from . import views

urlpatterns = [
    path("day/", views.page, name="day_page"),
    path("api/day/plan/", views.plan, name="day_plan"),
    path("api/day/state/", views.state, name="day_state"),
    path("api/day/save/", views.save, name="day_save"),
]
