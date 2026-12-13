from django.urls import path

from . import views

urlpatterns = [
    path("lakhli/", views.page, name="lakhli_page"),
    path("lakhli/capabilities/", views.capabilities, name="lakhli_capabilities"),
    path("lakhli/uploads/", views.upload_create, name="lakhli_upload_create"),
    path("lakhli/uploads/<str:token>/chunk/", views.upload_chunk, name="lakhli_upload_chunk"),
    path("lakhli/conversations/", views.conversation_collection, name="lakhli_conversations"),
    path("lakhli/conversations/<int:pk>/", views.conversation_detail, name="lakhli_conversation"),
    path(
        "lakhli/conversations/<int:pk>/messages/",
        views.conversation_messages,
        name="lakhli_messages",
    ),
    path(
        "lakhli/conversations/<int:pk>/follow-up/",
        views.conversation_follow_up,
        name="lakhli_follow_up",
    ),
    path("lakhli/summaries/", views.summary_collection, name="lakhli_summaries"),
    path("lakhli/summaries/<int:pk>/", views.summary_detail, name="lakhli_summary"),
]
