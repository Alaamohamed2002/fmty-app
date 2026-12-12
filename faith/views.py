"""الرسائل الدينية and the two games: pages and the small JSON calls behind them.

All the text she reads comes from the bundled file, so opening a page never waits on the
internet. What needs an account is only her own things: the links she saves and the days
she played.
"""
import json

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from . import adhkar, games, quran, seerah

# Links we put there ourselves, so they are one tap away even before she saves anything.
# Alaa sent the first one for the seerah; more can be added to this list as they come.
CURATED_BREAK_LINKS = [
    {
        "label": "د. هشام عصمت",
        "url": "https://www.facebook.com/profile.php?id=61579383663293",
        "note": "صفحة د. هشام عصمت على فيسبوك — السيرة",
        "note_en": "Dr Hesham Esmat's Facebook page — the seerah",
    },
]
from .models import BreakLink, PlayDay, streak_for


def _json_body(request):
    if request.content_type == "application/json" and request.body:
        try:
            return json.loads(request.body), None
        except ValueError:
            return None, JsonResponse({"error": "invalid_json", "message": "مش فاهمين الطلب."}, status=400)
    return request.POST.dict(), None


def _daily_seed(user, day):
    return f"daily:{day.isoformat()}:{user.id}"


@require_GET
@login_required
@never_cache
def page(request):
    return render(
        request,
        "faith/faith.html",
        {
            "surahs": quran.surah_list(),
            "source": quran.source(),
            "curated": CURATED_BREAK_LINKS,
            "adhkar_chapters": adhkar.chapters(),
            "adhkar_source": adhkar.adhkar_source(),
            "hadith": adhkar.hadith_list(),
            "hadith_count_ar": adhkar.arabic_number(len(adhkar.hadith_list())),
            "hadith_source": adhkar.hadith_source(),
            "seerah_stories": seerah.stories(),
            "seerah_meta": seerah.meta(),
        },
    )


@require_GET
@login_required
def surah(request, number):
    found = quran.surah(number)
    if not found:
        return JsonResponse({"error": "not_found", "message": "السورة مش موجودة."}, status=404)
    return JsonResponse({"surah": found})


@require_GET
@login_required
def break_links(request):
    return JsonResponse({"links": [link.as_dict() for link in BreakLink.objects.filter(owner=request.user)]})


@require_POST
@login_required
def add_break_link(request):
    data, error = _json_body(request)
    if error:
        return error
    title = str(data.get("title") or "").strip()
    url = str(data.get("url") or "").strip()
    if not title:
        return JsonResponse({"error": "title_required", "message": "اكتبي اسم الحاجة."}, status=400)
    if not url.lower().startswith(("http://", "https://")):
        return JsonResponse({"error": "bad_url", "message": "اللينك يبدأ بـ https://."}, status=400)
    link = BreakLink.objects.create(owner=request.user, title=title[:120], url=url[:500])
    return JsonResponse({"link": link.as_dict()}, status=201)


@require_POST
@login_required
def delete_break_link(request, link_id):
    link = get_object_or_404(BreakLink, id=link_id, owner=request.user)
    link.delete()
    return JsonResponse({"deleted": True})


@require_GET
@login_required
@never_cache
def games_page(request):
    today = timezone.localdate()
    return render(
        request,
        "faith/games.html",
        {
            "streak": streak_for(request.user, today),
            "played_today": PlayDay.objects.filter(owner=request.user, day=today).exists(),
        },
    )


@require_GET
@login_required
def new_question(request):
    kind = request.GET.get("kind") or "complete"
    if kind == "order":
        return JsonResponse({"question": games.order_ayah()})
    return JsonResponse({"question": games.complete_ayah()})


@require_POST
@login_required
def answer(request):
    data, error = _json_body(request)
    if error:
        return error
    try:
        correct, right = games.mark(data.get("token"), data.get("given"))
    except ValueError:
        return JsonResponse({"error": "bad_token", "message": "السؤال ده قديم، ابدئي واحد جديد."}, status=400)
    return JsonResponse({"correct": correct, "answer": right})


@require_GET
@login_required
def daily(request):
    today = timezone.localdate()
    questions = games.daily(_daily_seed(request.user, today))
    return JsonResponse(
        {
            "questions": questions,
            "played_today": PlayDay.objects.filter(owner=request.user, day=today).exists(),
            "streak": streak_for(request.user, today),
        }
    )


@require_POST
@login_required
def finish_daily(request):
    """Both of the day's questions, answered right, mark the day as played."""
    data, error = _json_body(request)
    if error:
        return error
    today = timezone.localdate()
    expected = {item["reference"]: item["token"] for item in games.daily(_daily_seed(request.user, today))}
    given = data.get("answers") or []
    if len(given) < len(expected):
        return JsonResponse({"error": "incomplete", "message": "لسه فيه سؤال."}, status=400)
    for item in given:
        try:
            payload = games.signing.loads(item.get("token") or "", salt=games.SALT, max_age=games.MAX_AGE)
        except games.signing.BadSignature:
            return JsonResponse({"error": "bad_token", "message": "السؤال ده قديم."}, status=400)
        if payload["ref"] not in expected:
            return JsonResponse({"error": "not_daily", "message": "ده مش سؤال النهاردة."}, status=400)
        correct, _ = games.mark(item.get("token"), item.get("given"))
        if not correct:
            return JsonResponse({"error": "wrong", "message": "فيه إجابة غلط."}, status=400)
    PlayDay.objects.get_or_create(owner=request.user, day=today)
    return JsonResponse(
        {
            "streak": streak_for(request.user, today),
            "days": PlayDay.objects.filter(owner=request.user).count(),
        }
    )
