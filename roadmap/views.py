"""The roadmap page and the one endpoint it talks to.

The page is public: it holds no account data and nothing private, so a student can use
it before signing up. The track content comes from a data file, not from the database.
"""
import json

from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from . import matching


def _track_json(track):
    return {
        "id": track["id"],
        "name_ar": track.get("name_ar", ""),
        "name_en": track.get("name_en", ""),
        "summary_ar": track.get("summary_ar", ""),
        "level": track.get("level", ""),
        "total_weeks": track.get("total_weeks", ""),
        "steps": [
            {
                "order": step.get("order", 0),
                "name": step.get("name", ""),
                "subtitle_ar": step.get("subtitle_ar", ""),
                "weeks": step.get("weeks", ""),
                "why_ar": step.get("why_ar", ""),
                "goal_ar": step.get("goal_ar", ""),
                "learn_ar": step.get("learn_ar", []),
                "project_ar": step.get("project_ar", ""),
                "resources": [
                    {
                        "title_ar": resource.get("title_ar", ""),
                        "url": resource.get("url", ""),
                        "lang": resource.get("lang", ""),
                        "provider": resource.get("provider", ""),
                        "kind": resource.get("kind", ""),
                        "free": resource.get("free", True),
                        "note_ar": resource.get("note_ar", ""),
                    }
                    for resource in step.get("resources", [])
                ],
            }
            for step in matching.steps_of(track)
        ],
    }


@require_GET
@never_cache
def page(request):
    return render(
        request,
        "roadmap/roadmap.html",
        {
            "tracks": matching.track_names(),
            "updated_at": matching.load_tracks().get("updated_at", ""),
        },
    )


@require_POST
def match(request):
    if request.content_type == "application/json" and request.body:
        try:
            data = json.loads(request.body)
        except ValueError:
            return JsonResponse({"error": "invalid_json", "message": "مش فاهمين الطلب."}, status=400)
    else:
        data = request.POST.dict()
    query = str(data.get("query") or "").strip()
    if not query:
        return JsonResponse(
            {"error": "query_required", "message": "اكتبي اسم المجال اللي عايزة تذاكريه."},
            status=400,
        )
    if len(query) > 120:
        query = query[:120]

    track = matching.match(query)
    if track is None:
        return JsonResponse(
            {
                "matched": False,
                "query": query,
                "message": "مفيش مسار بالاسم ده لسه. اللي موجود دلوقتي:",
                "tracks": matching.track_names(),
            }
        )
    return JsonResponse({"matched": True, "query": query, "track": _track_json(track)})
