from django.urls import path

from . import views

urlpatterns = [
    path("ask/", views.ask_page, name="ask_page"),
    path("api/lessons/", views.lesson_collection, name="lesson_collection"),
    path("api/chats/", views.thread_collection, name="chat_threads"),
    path("api/chats/<int:pk>/", views.thread_detail, name="chat_thread"),
    path("api/lessons/ask/", views.ask, name="lesson_ask"),
    path("api/lessons/<int:lesson_id>/ask/", views.ask, name="lesson_ask_saved"),
]
