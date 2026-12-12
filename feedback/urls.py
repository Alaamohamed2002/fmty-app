from django.urls import path

from . import views

urlpatterns = [
    path("feedback/", views.page, name="feedback_page"),
]
