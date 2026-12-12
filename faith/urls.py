from django.urls import path

from . import views

urlpatterns = [
    path("faith/", views.page, name="faith_page"),
    path("faith/api/surah/<int:number>/", views.surah, name="faith_surah"),
    path("faith/api/break/", views.break_links, name="faith_break_links"),
    path("faith/api/break/add/", views.add_break_link, name="faith_break_add"),
    path("faith/api/break/<int:link_id>/delete/", views.delete_break_link, name="faith_break_delete"),
    path("games/", views.games_page, name="games_page"),
    path("games/api/new/", views.new_question, name="games_new"),
    path("games/api/answer/", views.answer, name="games_answer"),
    path("games/api/daily/", views.daily, name="games_daily"),
    path("games/api/daily/finish/", views.finish_daily, name="games_daily_finish"),
]
