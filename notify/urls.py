from django.urls import path

from . import views

urlpatterns = [
    path("notifications/", views.page, name="notifications"),
    path("notifications/api/count/", views.count, name="notifications_count"),
    path("notifications/api/read/", views.mark_read, name="notifications_read"),
]
