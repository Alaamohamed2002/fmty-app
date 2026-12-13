"""لخصلي: the model writes the summary, the local summariser is the safety net."""
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from chat import providers

from . import processing, summarizer
from .models import Conversation, Message

User = get_user_model()
PASSWORD = "Fmty-2026-strong"
LESSON = (
    "البناء الضوئي هو العملية اللي بتصنع بيها النبتة غذاءها بنفسها. "
    "النبتة بتاخد الماء من التربة عن طريق الجذور، وبتاخد ثاني أكسيد الكربون من الهوا. "
    "الكلوروفيل هو الصبغة الخضراء اللي بتمتص ضوء الشمس جوه البلاستيدات الخضراء. "
    "الجلوكوز هو السكر اللي بتستخدمه النبتة في النمو وفي تخزين الطاقة. "
    "الأكسجين بيتطلع من الورقة للهوا كناتج ثانوي عن العملية."
)
_real_call = providers._call


def model_reply(text):
    return {"candidates": [{"content": {"parts": [{"text": text}]}}]}


class SummarizerTests(TestCase):
    def setUp(self):
        self.calls = []

    def tearDown(self):
        providers._call = _real_call

    def test_the_model_summary_is_used_and_labelled(self):
        def fake_call(key, payload):
            self.calls.append(payload)
            return model_reply("- البناء الضوئي بيحصل في البلاستيدات الخضراء.\n- الكلوروفيل بيمتص ضوء الشمس.")

        with self.settings(GEMINI_API_KEY="test-key"):
            providers._call = fake_call
            text, engine = summarizer.summarize(LESSON, "medium")
        self.assertEqual(engine, summarizer.MODEL_ENGINE)
        self.assertIn("البلاستيدات", text)
        self.assertTrue(text.startswith("• "))
        self.assertEqual(self.calls[0]["system_instruction"]["parts"][0]["text"], summarizer.SYSTEM_PROMPT)

    def test_a_missing_key_falls_back_to_the_local_summariser(self):
        with self.settings(GEMINI_API_KEY=""):
            text, engine = summarizer.summarize(LESSON, "medium")
        self.assertEqual(engine, processing.ENGINE)
        self.assertTrue(text.strip())

    def test_a_failing_model_falls_back_too(self):
        def boom(key, payload):
            raise providers.Upstream()

        with self.settings(GEMINI_API_KEY="test-key"):
            providers._call = boom
            text, engine = summarizer.summarize(LESSON, "medium")
        self.assertEqual(engine, processing.ENGINE)
        self.assertTrue(text.strip())

    def test_an_empty_model_answer_falls_back(self):
        with self.settings(GEMINI_API_KEY="test-key"):
            providers._call = lambda key, payload: model_reply("   ")
            text, engine = summarizer.summarize(LESSON, "medium")
        self.assertEqual(engine, processing.ENGINE)


class EndpointEngineTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="s@example.com", password=PASSWORD, name="س")
        self.client.force_login(self.user)
        self.conversation = Conversation.objects.create(owner=self.user, title="درس")

    def tearDown(self):
        providers._call = _real_call

    def test_the_stored_reply_records_which_engine_ran(self):
        with self.settings(GEMINI_API_KEY="test-key"):
            providers._call = lambda key, payload: model_reply("- نقطة أولى من الموديل.\n- نقطة تانية من الموديل.")
            response = self.client.post(
                reverse("lakhli_messages", args=[self.conversation.pk]),
                data={"text": LESSON},
                content_type="application/json",
            )
        self.assertEqual(response.status_code, 201, response.content)
        reply = Message.objects.filter(role=Message.Role.ASSISTANT).latest("id")
        self.assertEqual(reply.engine, summarizer.MODEL_ENGINE)
        self.assertIn("الموديل", reply.text)

    def test_without_a_key_the_reply_says_local(self):
        with self.settings(GEMINI_API_KEY=""):
            response = self.client.post(
                reverse("lakhli_messages", args=[self.conversation.pk]),
                data={"text": LESSON},
                content_type="application/json",
            )
        self.assertEqual(response.status_code, 201, response.content)
        reply = Message.objects.filter(role=Message.Role.ASSISTANT).latest("id")
        self.assertEqual(reply.engine, processing.ENGINE)
