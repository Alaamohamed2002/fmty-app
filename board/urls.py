from django.urls import path

from . import views

urlpatterns = [
    path("board/", views.page, name="board_page"),
    path("api/board/tasks/", views.tasks, name="board_tasks"),
    path("api/board/tasks/create/", views.create, name="board_create"),
    path("api/board/tasks/<int:task_id>/update/", views.update, name="board_update"),
    path("api/board/tasks/<int:task_id>/delete/", views.delete, name="board_delete"),
]
