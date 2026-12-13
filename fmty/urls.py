from django.contrib import admin
from django.urls import include, path

from accounts import views

urlpatterns = [
    path("", views.home, name="home"),
    path("", include("accounts.urls")),
    path("", include("lakhli.urls")),
    path("", include("exams.urls")),
    path("", include("chat.urls")),
    path("", include("roadmap.urls")),
    path("", include("dayplan.urls")),
    path("", include("board.urls")),
    path("", include("faith.urls")),
    path("", include("feedback.urls")),
    path("", include("notify.urls")),
    path("", include("notes.urls")),
    path("sw.js", views.service_worker, name="service_worker"),
    path("offline/", views.offline, name="offline"),
    path("robots.txt", views.robots_txt, name="robots"),
    path("sitemap.xml", views.sitemap_xml, name="sitemap"),
    path("admin/", admin.site.urls),
]
