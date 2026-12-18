"""The roadmap page and the one endpoint it talks to.

The page is public: it holds no account data and nothing private, so a student can use
it before signing up. The track content comes from a data file, not from the database.
"""
import json

from django.core.cache import cache
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from chat.providers import ChatError

from . import cache_key, generator, matching, models
from .models import Resource, Roadmap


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
        # No ready path is not the end of it: the page can have one built for exactly
        # what was typed. ``can_generate`` tells it whether that needs a sign-in first.
        return JsonResponse(
            {
                "matched": False,
                "query": query,
                "message": "مفيش مسار جاهز بالاسم ده، بس نقدر نعملك واحد:",
                "tracks": matching.track_names(),
                "can_generate": request.user.is_authenticated,
            }
        )
    return JsonResponse({"matched": True, "query": query, "track": _track_json(track)})


# ---------------------------------------------------------------------------
# Generated roadmaps: the model orders the steps, the catalogue supplies the links
# ---------------------------------------------------------------------------

GENERATIONS_PER_HOUR = 10
STALE_AFTER_DAYS = 60


def _api_error(code, message, status, **extra):
    body = {"error": code, "message": message}
    body.update(extra)
    return JsonResponse(body, status=status)


def _generation_key(user):
    return f"roadmap-generate-{user.id}"


def generations_used(user):
    return cache.get(_generation_key(user), 0)


def count_generation(user):
    key = _generation_key(user)
    cache.add(key, 0, timeout=3600)
    try:
        return cache.incr(key)
    except ValueError:
        cache.set(key, 1, timeout=3600)
        return 1


def _candidates(track):
    """Which verified resources the model may pick from.

    Only resources that plausibly belong to what was typed. Handing a veterinary
    student the front-end catalogue produced a front-end path with real front-end
    links on it: the model obeyed, and the page would have been wrong. A track with
    no matching resource gets an empty catalogue, so every step comes back with no
    source instead of a link to something unrelated.
    """
    curated = matching.match(track)
    active = list(Resource.objects.filter(is_active=True))
    if curated is not None:
        own = [resource for resource in active if curated["id"] in resource.topic_list]
        if own:
            return own
    text = matching.normalize(track)
    words = {word for word in text.split() if len(word) > 2}
    fitting = [
        resource
        for resource in active
        if any(
            matching.normalize(topic) in text or (words and matching.normalize(topic) in words)
            for topic in resource.topic_list
        )
    ]
    fitting.sort(key=lambda resource: -resource.verified_at.toordinal())
    return fitting


def _roadmap_json(entry):
    return {
        "matched": True,
        "generated": True,
        "track": entry.track_label,
        "language": entry.language,
        "cache_key": entry.cache_key,
        "created_at": entry.created_at.isoformat(),
        "serve_count": entry.serve_count,
        "steps": entry.steps,
    }


@require_POST
def generate_roadmap(request):
    if not request.user.is_authenticated:
        return _api_error("login_required", "لازم تدخلي الأول عشان نعمل خريطة.", 401)

    if request.content_type == "application/json" and request.body:
        try:
            data = json.loads(request.body)
        except ValueError:
            return _api_error("invalid_json", "مش فاهمين الطلب.", 400)
    else:
        data = request.POST.dict()

    track = str(data.get("track") or "").strip()
    if len(track) < 2:
        return _api_error("track_required", "اكتبي اسم الموضوع اللي عايزة تذاكريه.", 400)
    if len(track) > 80:
        return _api_error("track_too_long", "اسم الموضوع طويل أوي. اختصريه.", 400)

    key = cache_key.cache_key(track)
    language = cache_key.language_of(track)
    version = models.catalogue_version()
    now = timezone.now()

    entry = Roadmap.objects.filter(cache_key=key).first()
    if (
        entry is not None
        and entry.catalogue_version == version
        and (now - entry.created_at).days < STALE_AFTER_DAYS
    ):
        entry.last_served_at = now
        entry.serve_count = entry.serve_count + 1
        entry.save(update_fields=["last_served_at", "serve_count"])
        return JsonResponse(_roadmap_json(entry))

    if generations_used(request.user) >= GENERATIONS_PER_HOUR:
        return _api_error(
            "throttled",
            "وصلتي لحد الخرائط الجديدة في الساعة. جرّبي تاني بعد شوية.",
            429,
        )

    # An empty catalogue is not a reason to refuse: the model still orders real steps
    # for the subject, and every step without a checked source says so on the page.
    # Refusing here made the whole tool dead for every subject but the curated one.
    resources = _candidates(track)

    try:
        steps = generator.generate(track, resources, language)
    except ChatError as error:
        message = error.message
        if error.code == "key_missing":
            message = "باني الخرائط مش متظبط على السيرفر لسه."
        response = _api_error(error.code, message, error.status)
        retry_after = getattr(error, "retry_after", None)
        if retry_after:
            response["Retry-After"] = str(retry_after)
        return response

    count_generation(request.user)
    entry, _ = Roadmap.objects.update_or_create(
        cache_key=key,
        defaults={
            "track_label": track,
            "language": language,
            "steps": steps,
            "catalogue_version": version,
            "model": generator.MODEL,
            "last_served_at": now,
            "serve_count": 1,
        },
    )
    return JsonResponse(_roadmap_json(entry), status=201)
