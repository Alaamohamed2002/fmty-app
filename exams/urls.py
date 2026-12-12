from django.urls import path

from . import views

urlpatterns = [
    path("exams/", views.page, name="exam_page"),
    path("exams/api/summaries/", views.summary_collection, name="exam_summaries"),
    path("exams/api/exams/", views.exam_create, name="exam_create"),
    path("exams/api/exams/list/", views.exam_collection, name="exam_list"),
    path("exams/api/exams/<int:pk>/", views.exam_detail, name="exam_detail"),
    path("exams/api/exams/<int:pk>/approve/", views.exam_approve, name="exam_approve"),
    path("exams/api/exams/<int:pk>/reopen/", views.exam_reopen, name="exam_reopen"),
    path(
        "exams/api/exams/<int:pk>/questions/",
        views.question_create,
        name="exam_question_create",
    ),
    path(
        "exams/api/exams/<int:pk>/questions/<int:question_id>/",
        views.question_update,
        name="exam_question_update",
    ),
    path(
        "exams/api/exams/<int:pk>/questions/<int:question_id>/delete/",
        views.question_delete,
        name="exam_question_delete",
    ),
    path("exams/<int:pk>/paper.pdf", views.paper_pdf, name="exam_paper_pdf"),
    path("exams/<int:pk>/key.pdf", views.key_pdf, name="exam_key_pdf"),
]
