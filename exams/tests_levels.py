"""The model writes the questions at the level asked for; the rules stay as the fallback."""
import json

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from . import ai, generate
from .models import Exam
from .tests_fixtures.lesson import LESSON_AR

User = get_user_model()
PASSWORD = "Fmty-2026-strong"


def model_reply(questions):
    return {
        "candidates": [
            {
                "content": {"parts": [{"text": json.dumps({"questions": questions}, ensure_ascii=False)}]},
                "finishReason": "STOP",
            }
        ],
        "usageMetadata": {"promptTokenCount": 700, "candidatesTokenCount": 300},
    }


def four_questions():
    """A shape the model really could return: one of each kind, plus one more."""
    return [
        {
            "kind": "mcq",
            "prompt": "إيه اسم الصبغة الخضراء اللي بتمتص ضوء الشمس في الورقة؟",
            "options": ["الكلوروفيل", "الجلوكوز", "النشا", "الماء"],
            "answer": "الكلوروفيل",
        },
        {
            "kind": "tf",
            "prompt": "الأكسجين بيتطلع من الورقة للهوا كناتج ثانوي عن العملية.",
            "options": [],
            "answer": "true",
        },
        {
            "kind": "fill",
            "prompt": "النبتة بتاخد ______ من التربة عن طريق الجذور.",
            "options": [],
            "answer": "الماء",
        },
        {
            # an "apply" question: the same idea from the lesson, in a new situation
            "kind": "mcq",
            "prompt": "نبتة عندها ماء وثاني أكسيد كربون وضوء شمس، إيه اللي بيتحول لجلوكوز؟",
            "options": ["الماء وثاني أكسيد الكربون", "النشا", "التربة", "الأكسجين"],
            "answer": "الماء وثاني أكسيد الكربون",
        },
    ]


class ValidationTests(TestCase):
    def plan(self):
        return {"mcq": 2, "tf": 1, "fill": 1}

    def test_a_good_answer_is_kept_in_the_ordered_shape(self):
        kept = ai.validate_questions({"questions": four_questions()}, self.plan(), LESSON_AR)
        self.assertEqual(len(kept), 4)
        self.assertEqual([q["kind"] for q in kept].count("mcq"), 2)

    def test_a_question_with_nothing_from_the_lesson_is_dropped(self):
        questions = four_questions()
        questions[2]["prompt"] = "من أول رئيس لأمريكا؟ ______"
        questions[2]["answer"] = "واشنطن"
        kept = ai.validate_questions({"questions": questions}, self.plan(), LESSON_AR)
        self.assertEqual(len(kept), 3)
        self.assertNotIn("واشنطن", [q["answer"] for q in kept])

    def test_a_multiple_choice_question_whose_answer_is_not_an_option_is_dropped(self):
        questions = four_questions()
        questions[0]["answer"] = "حاجة مش في الاختيارات"
        kept = ai.validate_questions({"questions": questions}, self.plan(), LESSON_AR)
        self.assertEqual(len(kept), 3)

    def test_a_multiple_choice_question_with_repeated_options_is_dropped(self):
        questions = four_questions()
        questions[0]["options"] = ["الكلوروفيل", "الكلوروفيل", "النشا", "الماء"]
        kept = ai.validate_questions({"questions": questions}, self.plan(), LESSON_AR)
        self.assertEqual(len(kept), 3)

    def test_a_true_false_answer_that_is_neither_is_dropped(self):
        questions = four_questions()
        questions[1]["answer"] = "يمكن"
        kept = ai.validate_questions({"questions": questions}, self.plan(), LESSON_AR)
        self.assertEqual(len(kept), 3)

    def test_an_arabic_true_false_answer_is_understood(self):
        questions = four_questions()
        questions[1]["answer"] = "صح"
        kept = ai.validate_questions({"questions": questions}, self.plan(), LESSON_AR)
        self.assertEqual([q["answer"] for q in kept if q["kind"] == "tf"], ["true"])

    def test_links_and_markup_are_stripped_out_of_the_text(self):
        questions = four_questions()
        questions[2]["prompt"] = "النبتة بتاخد <b>______</b> من التربة https://fake.example/x"
        kept = ai.validate_questions({"questions": questions}, self.plan(), LESSON_AR)
        prompt = [q["prompt"] for q in kept if q["kind"] == "fill"][0]
        self.assertNotIn("http", prompt)
        self.assertNotIn("<b>", prompt)

    def test_the_same_question_twice_is_kept_once(self):
        questions = four_questions() + [dict(four_questions()[0])]
        kept = ai.validate_questions({"questions": questions}, self.plan(), LESSON_AR)
        prompts = [q["prompt"] for q in kept]
        self.assertEqual(len(prompts), len(set(prompts)))

    def test_more_than_asked_is_cut_to_the_plan(self):
        questions = four_questions() * 3
        kept = ai.validate_questions({"questions": questions}, {"mcq": 1, "tf": 1, "fill": 1}, LESSON_AR)
        self.assertEqual(len(kept), 3)


@override_settings(GEMINI_API_KEY="test-key")
class EngineTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="levels@example.com", password=PASSWORD)
        self.client.force_login(self.user)
        self.calls = []
        self._real = ai._call

    def tearDown(self):
        ai._call = self._real

    def stub(self, questions):
        def fake(key, payload):
            self.calls.append(payload)
            return model_reply(questions)

        ai._call = fake

    def stub_failure(self, error):
        def fake(key, payload):
            self.calls.append(payload)
            raise error

        ai._call = fake

    def create(self, difficulty="medium", types=("mcq", "tf", "fill"), count=4):
        return self.client.post(
            reverse("exam_create"),
            data=json.dumps(
                {
                    "source_kind": "text",
                    "text": LESSON_AR,
                    "types": list(types),
                    "count": count,
                    "difficulty": difficulty,
                    "language": "ar",
                }
            ),
            content_type="application/json",
        )

    def test_the_model_writes_the_questions_and_the_exam_says_so(self):
        self.stub(four_questions())
        response = self.create()
        self.assertEqual(response.status_code, 201)
        exam = response.json()["exam"]
        self.assertEqual(exam["engine_note"], "model")
        self.assertEqual(exam["engine"], ai.ENGINE)
        self.assertEqual(len(exam["questions"]), 4)

    def test_the_level_is_asked_for_in_the_prompt(self):
        for difficulty, marker in (
            ("easy", "سؤال مباشر"),
            ("medium", "مسألة أو موقف جديد"),
            ("hard", "اربط فكرتين"),
        ):
            self.stub(four_questions())
            self.create(difficulty=difficulty)
            prompt = self.calls[-1]["contents"][0]["parts"][0]["text"]
            self.assertIn(marker, prompt)
            self.assertIn(LESSON_AR[:40], prompt)

    def test_a_missing_key_falls_back_to_the_rules_and_says_so(self):
        with self.settings(GEMINI_API_KEY=""):
            response = self.create(count=6)
        self.assertEqual(response.status_code, 201)
        exam = response.json()["exam"]
        self.assertEqual(exam["engine_note"], "rules")
        self.assertEqual(exam["engine"], generate.ENGINE)
        self.assertEqual(len(exam["questions"]), 6)
        self.assertEqual(self.calls, [])

    def test_a_busy_model_falls_back_instead_of_failing_the_teacher(self):
        self.stub_failure(ai.Busy())
        response = self.create(count=6)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["exam"]["engine_note"], "rules")

    def test_a_timeout_falls_back_too(self):
        self.stub_failure(ai.TimedOut())
        response = self.create(count=6)
        self.assertEqual(response.json()["exam"]["engine_note"], "rules")

    def test_an_answer_we_cannot_use_falls_back_after_two_tries(self):
        self.stub([{"kind": "essay", "prompt": "اكتب مقال", "options": [], "answer": "x"}])
        response = self.create(count=6)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["exam"]["engine_note"], "rules")
        self.assertEqual(len(self.calls), 2)

    def test_a_short_answer_from_the_model_is_not_padded_with_half_a_paper(self):
        self.stub(four_questions()[:2])
        response = self.create(count=4)
        self.assertEqual(response.json()["exam"]["engine_note"], "rules")
        self.assertEqual(len(response.json()["exam"]["questions"]), 4)

    def test_the_model_questions_reach_the_review_screen_and_the_pdfs(self):
        self.stub(four_questions())
        exam = Exam.objects.create(
            owner=self.user, title="امتحان", types=["mcq", "tf", "fill"], question_count=4,
            difficulty="medium", engine=ai.ENGINE, engine_note="model",
        )
        from .models import Question

        for item in four_questions():
            Question.objects.create(
                exam=exam, position=len(exam.questions.all()) + 1, kind=item["kind"],
                prompt=item["prompt"], options=item["options"], answer=item["answer"],
            )
        approve = self.client.post(reverse("exam_approve", args=[exam.id]))
        self.assertEqual(approve.status_code, 200)
        paper = self.client.get(reverse("exam_paper_pdf", args=[exam.id]))
        key = self.client.get(reverse("exam_key_pdf", args=[exam.id]))
        self.assertEqual(paper.status_code, 200)
        self.assertEqual(key.status_code, 200)
        self.assertGreater(len(key.content), len(paper.content))
