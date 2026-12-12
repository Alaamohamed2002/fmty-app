from django.urls import path

from . import views

urlpatterns = [
    path("feedback/", views.page, name="feedback_page"),
    path("feedback/inbox/", views.inbox, name="feedback_inbox"),
]
