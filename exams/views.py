"""Endpoints for اعمل امتحان.

Every endpoint needs a signed-in account, and every read is scoped to that account:
another person's exam answers exactly like an exam that does not exist.
"""
import json
import logging
from functools import wraps

from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from chat.providers import ChatError
from lakhli import processing as lakhli_processing
from lakhli import readers
from lakhli.models import PendingUpload, SavedSummary

from . import ai, generate, pdf
from .models import Exam, Question
from .selectors import exam_for, exams_for, question_for, summaries_for

logger = logging.getLogger(__name__)

TITLE_FROM_TEXT = 70


def login_required_page(view):
    @wraps(view)
    def inner(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect(f"/login/?next={request.path}")
        return view(request, *args, **kwargs)

    return inner


def api_login_required(view):
    @wraps(view)
    def inner(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return JsonResponse(
                {"error": "login_required", "message": "لازم تدخل الأول."}, status=401
            )
        return view(request, *args, **kwargs)

    return inner


def payload(request):
    if request.content_type == "application/json" and request.body:
        try:
            data = json.loads(request.body)
        except ValueError:
            return None
        return data if isinstance(data, dict) else None
    return request.POST.dict()


def error(code, message, status=400, **extra):
    body = {"error": code, "message": message}
    body.update(extra)
    return JsonResponse(body, status=status)


def title_from_text(text):
    first_line = " ".join(text.strip().splitlines()[0].split())
    for mark in (".", "؟", "!", "،", "؛"):
        cut = first_line.find(mark)
        if 0 < cut <= 80:
            first_line = first_line[:cut]
            break
    if len(first_line) > TITLE_FROM_TEXT:
        first_line = first_line[:TITLE_FROM_TEXT]
        if " " in first_line:
            first_line = first_line[: first_line.rfind(" ")]
    return first_line.strip(" .،؛؟!") or "امتحان"


def question_json(question, with_answer=True):
    data = {
        "id": question.id,
        "position": question.position,
        "kind": question.kind,
        "prompt": question.prompt,
        "options": question.options,
        "edited": question.edited,
    }
    if with_answer:
        data["answer"] = question.answer
    return data


def exam_json(exam, with_answers=True):
    return {
        "id": exam.id,
        "title": exam.title,
        "status": exam.status,
        "source_kind": exam.source_kind,
        "types": exam.types,
        "question_count": exam.question_count,
        "difficulty": exam.difficulty,
        "language": exam.language,
        "engine": exam.engine,
        "engine_note": exam.engine_note,
        "created_at": exam.created_at.isoformat(),
        "approved_at": exam.approved_at.isoformat() if exam.approved_at else None,
        "questions": [question_json(q, with_answers) for q in exam.questions.all()],
    }


def _renumber(exam):
    for position, question in enumerate(exam.questions.all(), start=1):
        if question.position != position:
            question.position = position
            question.save(update_fields=["position"])


@require_GET
@login_required_page
@never_cache
def page(request):
    return render(request, "exams/exam.html")


@require_GET
@api_login_required
def summary_collection(request):
    return JsonResponse(
        {
            "summaries": [
                {
                    "id": summary.id,
                    "title": summary.title,
                    "length": summary.length,
                    "created_at": summary.created_at.isoformat(),
                    "words": len(summary.text.split()),
                }
                for summary in summaries_for(request.user)
            ]
        }
    )


@require_GET
@api_login_required
def exam_collection(request):
    return JsonResponse(
        {
            "exams": [
                {
                    "id": exam.id,
                    "title": exam.title,
                    "status": exam.status,
                    "question_count": exam.question_count,
                    "difficulty": exam.difficulty,
                    "created_at": exam.created_at.isoformat(),
                }
                for exam in exams_for(request.user)
            ]
        }
    )


@require_POST
@api_login_required
def exam_create(request):
    data = payload(request)
    if data is None:
        return error("invalid_json", "مش فاهمين الطلب.")

    raw_types = data.get("types") or []
    if isinstance(raw_types, str):
        raw_types = [part for part in raw_types.split(",") if part]
    types = [kind for kind in generate.KIND_ORDER if kind in set(raw_types)]
    try:
        count = int(data.get("count") or 10)
    except (TypeError, ValueError):
        return error("invalid_count", "عدد الأسئلة لازم يكون رقم.")
    difficulty = data.get("difficulty") or "medium"
    language = "en" if str(data.get("language", "ar")).startswith("en") else "ar"
    source_kind = data.get("source_kind") or "text"

    try:
        generate.check_request(types, count, difficulty)
    except generate.ExamError as exc:
        return error(exc.code, exc.message)

    pending = None
    upload_id = str(data.get("upload_id") or "").strip()
    if upload_id:
        pending = PendingUpload.objects.filter(token=upload_id, user=request.user).first()
        if pending is None:
            return error("upload_missing", "الرفع مش موجود. جرّبي ترفعي الملف تاني.", status=404)
        if pending.received_bytes < pending.total_bytes:
            return error("upload_incomplete", "الملف لسه بيترفع. استني لحد ما يخلص.", status=409)

    summary = None
    if source_kind == "summary":
        try:
            summary_id = int(data.get("summary_id"))
        except (TypeError, ValueError):
            return error("summary_required", "اختاري ملخص من «ملخصاتي» الأول.")
        summary = summaries_for(request.user).filter(pk=summary_id).first()
        if summary is None:
            return error("not_found", "مفيش ملخص بالرقم ده عندك.", status=404)
        lesson_text = summary.text
        title = summary.title
    elif pending is not None:
        # a PDF or a photo straight into the exam, without going through لخصلي
        try:
            lesson_text, _kind = readers.text_from_pending(pending)
        except lakhli_processing.ProcessingError as exc:
            return error(exc.code, exc.message)
        finally:
            pending.discard()
        title = title_from_text(lesson_text) if lesson_text else "امتحان"
    else:
        lesson_text = (data.get("text") or "").strip()
        title = title_from_text(lesson_text) if lesson_text else "امتحان"

    if not lesson_text:
        return error("lesson_required", "الصقي نص الدرس أو ارفعي ملفه الأول.")

    # the model first, at the level the teacher asked for; the rules-based generator
    # when the key is missing or the answer is not usable, and the page says which one ran
    engine = generate.ENGINE
    engine_note = "rules"
    items = None
    try:
        items = ai.generate_questions(
            lesson_text, types, count, difficulty, language=language
        )
        engine = ai.ENGINE
        engine_note = "model"
    except ChatError as exc:
        logger.info("exam fell back to the local rules: %s", getattr(exc, "code", "unknown"))
        items = None
    except generate.ExamError as exc:
        return error(exc.code, exc.message)

    if items is None:
        try:
            items = generate.generate_questions(lesson_text, types, count, difficulty)
        except generate.NotEnoughMaterial as exc:
            return error(exc.code, exc.message, available=exc.available)
        except generate.ExamError as exc:
            return error(exc.code, exc.message)

    exam = Exam.objects.create(
        owner=request.user,
        title=title,
        source_kind=Exam.SourceKind.SUMMARY if summary else Exam.SourceKind.TEXT,
        summary=summary,
        types=types,
        question_count=len(items),
        difficulty=difficulty,
        language=language,
        engine=engine,
        engine_note=engine_note,
    )
    Question.objects.bulk_create(
        [
            Question(
                exam=exam,
                position=item["position"],
                kind=item["kind"],
                prompt=item["prompt"],
                options=item["options"],
                answer=item["answer"],
            )
            for item in items
        ]
    )
    return JsonResponse({"exam": exam_json(exam)}, status=201)


@require_GET
@api_login_required
def exam_detail(request, pk):
    exam = exam_for(request.user, pk)
    if exam is None:
        return error("not_found", "مفيش امتحان بالرقم ده عندك.", status=404)
    return JsonResponse({"exam": exam_json(exam)})


@require_http_methods(["PATCH", "POST"])
@api_login_required
def question_update(request, pk, question_id):
    exam = exam_for(request.user, pk)
    if exam is None:
        return error("not_found", "مفيش امتحان بالرقم ده عندك.", status=404)
    if exam.status == Exam.Status.APPROVED:
        return error("exam_approved", "الامتحان معتمد. ارجعي لمراجعة الأسئلة الأول.")
    question = question_for(exam, question_id)
    if question is None:
        return error("not_found", "مفيش سؤال بالرقم ده في الامتحان.", status=404)
    data = payload(request)
    if data is None:
        return error("invalid_json", "مش فاهمين الطلب.")

    prompt = (data.get("prompt") or "").strip()
    if not prompt:
        return error("prompt_required", "اكتبي نص السؤال الأول.")
    answer = (data.get("answer") or "").strip()
    if not answer:
        return error("answer_required", "اكتبي الإجابة الصح.")
    options = question.options
    if question.kind == "mcq":
        options = [str(option).strip() for option in (data.get("options") or [])]
        if len(options) != 4 or any(not option for option in options):
            return error("options_required", "كل الاختيارات الأربعة لازم تكون مكتوبة.")
        if answer not in options:
            return error("answer_not_in_options", "الإجابة الصح لازم تكون واحدة من الاختيارات.")

    question.prompt = prompt
    question.answer = answer
    question.options = options
    question.edited = True
    question.save(update_fields=["prompt", "answer", "options", "edited"])
    return JsonResponse({"question": question_json(question)})


@require_POST
@api_login_required
def question_create(request, pk):
    exam = exam_for(request.user, pk)
    if exam is None:
        return error("not_found", "مفيش امتحان بالرقم ده عندك.", status=404)
    if exam.status == Exam.Status.APPROVED:
        return error("exam_approved", "الامتحان معتمد. ارجعي لمراجعة الأسئلة الأول.")
    data = payload(request)
    if data is None:
        return error("invalid_json", "مش فاهمين الطلب.")
    kind = data.get("kind") or "fill"
    if kind not in generate.KIND_ORDER:
        return error("unknown_type", "فيه نوع أسئلة مش معروف.")
    prompt = (data.get("prompt") or "").strip()
    answer = (data.get("answer") or "").strip()
    if not prompt:
        return error("prompt_required", "اكتبي نص السؤال الأول.")
    if not answer:
        return error("answer_required", "اكتبي الإجابة الصح.")
    options = []
    if kind == "mcq":
        options = [str(option).strip() for option in (data.get("options") or [])]
        if len(options) != 4 or any(not option for option in options):
            return error("options_required", "كل الاختيارات الأربعة لازم تكون مكتوبة.")
        if answer not in options:
            return error("answer_not_in_options", "الإجابة الصح لازم تكون واحدة من الاختيارات.")
    question = Question.objects.create(
        exam=exam,
        position=exam.questions.count() + 1,
        kind=kind,
        prompt=prompt,
        options=options,
        answer=answer,
        edited=True,
    )
    exam.question_count = exam.questions.count()
    exam.save(update_fields=["question_count"])
    return JsonResponse({"question": question_json(question)}, status=201)


@require_http_methods(["DELETE", "POST"])
@api_login_required
def question_delete(request, pk, question_id):
    exam = exam_for(request.user, pk)
    if exam is None:
        return error("not_found", "مفيش امتحان بالرقم ده عندك.", status=404)
    if exam.status == Exam.Status.APPROVED:
        return error("exam_approved", "الامتحان معتمد. ارجعي لمراجعة الأسئلة الأول.")
    question = question_for(exam, question_id)
    if question is None:
        return error("not_found", "مفيش سؤال بالرقم ده في الامتحان.", status=404)
    if exam.questions.count() <= 1:
        return error("last_question", "ما ينفعش تمسحي آخر سؤال في الامتحان.")
    question.delete()
    _renumber(exam)
    exam.question_count = exam.questions.count()
    exam.save(update_fields=["question_count"])
    return JsonResponse({"exam": exam_json(exam)})


@require_POST
@api_login_required
def exam_approve(request, pk):
    exam = exam_for(request.user, pk)
    if exam is None:
        return error("not_found", "مفيش امتحان بالرقم ده عندك.", status=404)
    if not exam.questions.exists():
        return error("no_questions", "الامتحان مفيش فيه أسئلة.")
    if exam.status != Exam.Status.APPROVED:
        exam.status = Exam.Status.APPROVED
        exam.approved_at = timezone.now()
        exam.save(update_fields=["status", "approved_at"])
    return JsonResponse(
        {
            "exam": exam_json(exam),
            "files": {
                "paper": request.build_absolute_uri(f"/exams/{exam.id}/paper.pdf"),
                "key": request.build_absolute_uri(f"/exams/{exam.id}/key.pdf"),
            },
        }
    )


@require_http_methods(["POST"])
@api_login_required
def exam_reopen(request, pk):
    """Put an approved exam back into review so a question can be fixed."""
    exam = exam_for(request.user, pk)
    if exam is None:
        return error("not_found", "مفيش امتحان بالرقم ده عندك.", status=404)
    exam.status = Exam.Status.DRAFT
    exam.approved_at = None
    exam.save(update_fields=["status", "approved_at"])
    return JsonResponse({"exam": exam_json(exam)})


def _pdf_response(request, pk, include_answers):
    exam = exam_for(request.user, pk)
    if exam is None:
        return error("not_found", "مفيش امتحان بالرقم ده عندك.", status=404)
    if include_answers and exam.status != Exam.Status.APPROVED:
        return error("not_approved", "اعتمدي الامتحان الأول عشان ينزل نموذج الإجابة.")
    try:
        content = pdf.build_pdf(exam, list(exam.questions.all()), include_answers)
    except pdf.PdfUnavailable:
        return error("pdf_unavailable", pdf.PdfUnavailable.message, status=503)
    suffix = "key" if include_answers else "paper"
    response = HttpResponse(content, content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="fmty-exam-{exam.id}-{suffix}.pdf"'
    return response


@require_GET
@api_login_required
def paper_pdf(request, pk):
    return _pdf_response(request, pk, include_answers=False)


@require_GET
@api_login_required
def key_pdf(request, pk):
    return _pdf_response(request, pk, include_answers=True)
