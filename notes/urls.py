from django.urls import path

from . import views

urlpatterns = [
    path("notes/", views.page, name="notes_page"),
    path("notes/api/", views.collection, name="notes_list"),
    path("notes/api/create/", views.create, name="notes_create"),
    path("notes/api/<int:note_id>/update/", views.update, name="notes_update"),
    path("notes/api/<int:note_id>/delete/", views.delete, name="notes_delete"),
]
