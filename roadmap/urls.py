from django.urls import path

from . import views

urlpatterns = [
    path("roadmap/", views.page, name="roadmap_page"),
    path("api/roadmap/match/", views.match, name="roadmap_match"),
    path("api/roadmap/", views.generate_roadmap, name="roadmap_generate"),
]
