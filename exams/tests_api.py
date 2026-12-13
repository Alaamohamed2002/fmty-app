"""The exam endpoints: what a signed-in teacher can do, and what another account cannot."""
import io
import json
import unicodedata

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from pypdf import PdfReader

from lakhli.models import SavedSummary

from . import pdf
from .models import Exam, Question
from .tests_fixtures.lesson import LESSON_AR

User = get_user_model()
PASSWORD = "Fmty-2026-strong"


class ExamApiTestCase(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(email="teacher@example.com", password=PASSWORD)
        self.other = User.objects.create_user(email="other@example.com", password=PASSWORD)
        self.client.force_login(self.owner)

    def create_exam(self, **overrides):
        body = {
            "source_kind": "text",
            "text": LESSON_AR,
            "types": ["mcq", "tf", "fill"],
            "count": 10,
            "difficulty": "medium",
            "language": "ar",
        }
        body.update(overrides)
        return self.client.post(
            reverse("exam_create"), data=json.dumps(body), content_type="application/json"
        )


class CreateTests(ExamApiTestCase):
    def test_an_exam_is_built_from_pasted_lesson_text(self):
        response = self.create_exam()
        self.assertEqual(response.status_code, 201)

    def test_an_exam_is_built_straight_from_an_uploaded_pdf(self):
        """No لخصلي step: the file is the lesson."""
        import pathlib as _path

        from lakhli.models import PendingUpload

        pdf_bytes = (_path.Path(__file__).parent.parent / "lakhli" / "tests_fixtures" / "lesson.pdf").read_bytes()
        created = self.client.post(
            reverse("lakhli_upload_create"),
            data=json.dumps({"filename": "lesson.pdf", "total_bytes": len(pdf_bytes)}),
            content_type="application/json",
        ).json()
        token = created["upload_id"]
        offset = 0
        while offset < len(pdf_bytes):
            piece = pdf_bytes[offset:offset + created["chunk_size"]]
            answer = self.client.post(
                reverse("lakhli_upload_chunk", args=[token]) + f"?offset={offset}",
                data=piece,
                content_type="application/octet-stream",
            )
            offset = answer.json()["received"]

        response = self.create_exam(text="", upload_id=token)
        self.assertEqual(response.status_code, 201, response.content)
        self.assertGreater(len(response.json()["exam"]["questions"]), 0)
        self.assertFalse(PendingUpload.objects.filter(token=token).exists())
        exam = response.json()["exam"]
        self.assertEqual(exam["status"], "draft")
        self.assertEqual(len(exam["questions"]), 10)
        self.assertEqual(exam["types"], ["mcq", "tf", "fill"])
        self.assertEqual(Exam.objects.count(), 1)
        self.assertEqual(Exam.objects.first().owner, self.owner)

    def test_an_exam_can_start_from_a_saved_summary(self):
        summary = SavedSummary.objects.create(owner=self.owner, title="البناء الضوئي", text=LESSON_AR)
        response = self.create_exam(source_kind="summary", summary_id=summary.id, text="")
        self.assertEqual(response.status_code, 201)
        exam = Exam.objects.get()
        self.assertEqual(exam.summary, summary)
        self.assertEqual(exam.source_kind, "summary")
        self.assertEqual(exam.title, "البناء الضوئي")

    def test_another_persons_summary_is_not_found(self):
        summary = SavedSummary.objects.create(owner=self.other, title="ملخص حد تاني", text=LESSON_AR)
        response = self.create_exam(source_kind="summary", summary_id=summary.id, text="")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["error"], "not_found")
        self.assertEqual(Exam.objects.count(), 0)

    def test_the_lesson_text_is_not_stored(self):
        """Only the title (a short slice) stays; the lesson itself is not kept."""
        self.create_exam()
        exam = Exam.objects.get()
        for field in exam._meta.get_fields():
            value = getattr(exam, field.name, None)
            if isinstance(value, str):
                self.assertNotIn(LESSON_AR[60:200], value)
                self.assertNotEqual(value, LESSON_AR)
        self.assertLess(len(exam.title), 120)

    def test_no_type_chosen_gets_a_named_error(self):
        response = self.create_exam(types=[])
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"], "types_required")

    def test_count_below_the_types_gets_a_named_error(self):
        response = self.create_exam(count=2)
        self.assertEqual(response.json()["error"], "count_too_small")

    def test_a_short_lesson_gets_a_named_error(self):
        response = self.create_exam(text="البناء الضوئي مهم جدا.")
        self.assertEqual(response.json()["error"], "text_too_short")

    def test_signing_out_is_not_enough_to_create_an_exam(self):
        self.client.logout()
        response = self.create_exam()
        self.assertEqual(response.status_code, 401)
        self.assertEqual(Exam.objects.count(), 0)


class ReviewTests(ExamApiTestCase):
    def setUp(self):
        super().setUp()
        self.exam = Exam.objects.create(owner=self.owner, title="امتحان", types=["fill"], question_count=2)
        self.question = Question.objects.create(
            exam=self.exam, position=1, kind="fill", prompt="النبتة بتاخد ______ من التربة.", answer="الماء"
        )
        Question.objects.create(
            exam=self.exam, position=2, kind="fill", prompt="______ هو السكر.", answer="الجلوكوز"
        )

    def test_a_question_can_be_fixed_and_is_marked_as_edited(self):
        response = self.client.post(
            reverse("exam_question_update", args=[self.exam.id, self.question.id]),
            data=json.dumps({"prompt": "النبتة بتاخد ______ من التربة عن طريق الجذور.", "answer": "الماء"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["question"]["edited"])
        self.question.refresh_from_db()
        self.assertIn("الجذور", self.question.prompt)

    def test_an_empty_question_is_refused(self):
        response = self.client.post(
            reverse("exam_question_update", args=[self.exam.id, self.question.id]),
            data=json.dumps({"prompt": "   ", "answer": "الماء"}),
            content_type="application/json",
        )
        self.assertEqual(response.json()["error"], "prompt_required")

    def test_a_teacher_can_add_a_question(self):
        response = self.client.post(
            reverse("exam_question_create", args=[self.exam.id]),
            data=json.dumps({"kind": "fill", "prompt": "______ بتعمل الغذاء.", "answer": "النبتة"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["question"]["position"], 3)
        self.exam.refresh_from_db()
        self.assertEqual(self.exam.question_count, 3)

    def test_deleting_a_question_renumbers_the_rest(self):
        first = self.exam.questions.first()
        response = self.client.post(reverse("exam_question_delete", args=[self.exam.id, first.id]))
        self.assertEqual(response.status_code, 200)
        positions = list(self.exam.questions.values_list("position", flat=True))
        self.assertEqual(positions, [1])
        self.exam.refresh_from_db()
        self.assertEqual(self.exam.question_count, 1)

    def test_the_last_question_cannot_be_deleted(self):
        self.exam.questions.exclude(pk=self.question.id).delete()
        response = self.client.post(reverse("exam_question_delete", args=[self.exam.id, self.question.id]))
        self.assertEqual(response.json()["error"], "last_question")

    def test_an_approved_exam_is_closed_for_editing_until_it_is_reopened(self):
        self.client.post(reverse("exam_approve", args=[self.exam.id]))
        response = self.client.post(
            reverse("exam_question_update", args=[self.exam.id, self.question.id]),
            data=json.dumps({"prompt": "سؤال جديد ______", "answer": "الماء"}),
            content_type="application/json",
        )
        self.assertEqual(response.json()["error"], "exam_approved")
        reopened = self.client.post(reverse("exam_reopen", args=[self.exam.id]))
        self.assertEqual(reopened.json()["exam"]["status"], "draft")


class IsolationTests(ExamApiTestCase):
    def setUp(self):
        super().setUp()
        self.exam = Exam.objects.create(owner=self.owner, title="امتحان خاص", types=["fill"], question_count=1)
        self.question = Question.objects.create(
            exam=self.exam, position=1, kind="fill", prompt="______ هو السكر.", answer="الجلوكوز"
        )
        self.client.force_login(self.other)

    def test_another_account_cannot_open_the_exam(self):
        response = self.client.get(reverse("exam_detail", args=[self.exam.id]))
        self.assertEqual(response.status_code, 404)

    def test_another_account_cannot_edit_or_delete_a_question(self):
        edit = self.client.post(
            reverse("exam_question_update", args=[self.exam.id, self.question.id]),
            data=json.dumps({"prompt": "سؤال ______", "answer": "شيء"}),
            content_type="application/json",
        )
        delete = self.client.post(reverse("exam_question_delete", args=[self.exam.id, self.question.id]))
        self.assertEqual(edit.status_code, 404)
        self.assertEqual(delete.status_code, 404)
        self.question.refresh_from_db()
        self.assertEqual(self.question.answer, "الجلوكوز")

    def test_another_account_cannot_approve_or_download(self):
        approve = self.client.post(reverse("exam_approve", args=[self.exam.id]))
        paper = self.client.get(reverse("exam_paper_pdf", args=[self.exam.id]))
        self.assertEqual(approve.status_code, 404)
        self.assertEqual(paper.status_code, 404)
        self.exam.refresh_from_db()
        self.assertEqual(self.exam.status, "draft")


class PdfTests(ExamApiTestCase):
    def setUp(self):
        super().setUp()
        response = self.create_exam(count=6, types=["fill", "mcq"], difficulty="easy")
        self.exam = Exam.objects.get()
        self.assertLess(response.status_code, 300)

    def text_of(self, response):
        reader = PdfReader(io.BytesIO(response.content))
        return "\n".join(page.extract_text() or "" for page in reader.pages)

    @staticmethod
    def plain(value):
        """Arabic letters back from their printed forms, without spaces or direction."""
        return unicodedata.normalize("NFKC", str(value)).replace(" ", "")

    def carries(self, text, value):
        """True when ``value`` is on the page, whatever direction the viewer reads it."""
        hay = self.plain(text)
        needle = self.plain(value)
        return needle in hay or needle[::-1] in hay

    def test_the_paper_downloads_and_carries_no_answers(self):
        response = self.client.get(reverse("exam_paper_pdf", args=[self.exam.id]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertIn("attachment", response["Content-Disposition"])
        text = self.text_of(response)
        first = self.exam.questions.first()
        self.assertTrue(self.carries(text, first.prompt.split("______")[0][:20]))
        # the paper carries no answer line at all, for any question
        self.assertFalse(self.carries(text, "الإجابة:"))

    def test_the_answer_key_needs_an_approved_exam(self):
        response = self.client.get(reverse("exam_key_pdf", args=[self.exam.id]))
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"], "not_approved")

    def test_the_answer_key_after_approval_carries_every_answer(self):
        self.client.post(reverse("exam_approve", args=[self.exam.id]))
        response = self.client.get(reverse("exam_key_pdf", args=[self.exam.id]))
        self.assertEqual(response.status_code, 200)
        text = self.text_of(response)
        for question in self.exam.questions.all():
            self.assertTrue(self.carries(text, question.answer), question.answer)

    def test_approving_returns_both_file_links(self):
        response = self.client.post(reverse("exam_approve", args=[self.exam.id]))
        self.assertEqual(response.status_code, 200)
        files = response.json()["files"]
        self.assertTrue(files["paper"].endswith(f"/exams/{self.exam.id}/paper.pdf"))
        self.assertTrue(files["key"].endswith(f"/exams/{self.exam.id}/key.pdf"))

    def test_an_english_exam_renders(self):
        exam = Exam.objects.create(
            owner=self.owner, title="Plants", types=["fill"], question_count=1, language="en"
        )
        Question.objects.create(
            exam=exam, position=1, kind="fill", prompt="The ______ makes food.", answer="plant"
        )
        response = self.client.get(reverse("exam_paper_pdf", args=[exam.id]))
        self.assertEqual(response.status_code, 200)
        text = self.text_of(response)
        self.assertIn("The ______ makes food.", text)
        self.assertNotIn("plant", text)  # the paper never carries the answer
        self.assertIn("Question paper", text)


class PageTests(TestCase):
    def test_the_exam_page_needs_a_signed_in_teacher(self):
        response = self.client.get(reverse("exam_page"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response["Location"])

    def test_the_page_opens_for_a_signed_in_teacher(self):
        user = User.objects.create_user(email="page@example.com", password=PASSWORD)
        self.client.force_login(user)
        response = self.client.get(reverse("exam_page"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "exams/exam.js", status_code=200)
