"""The lesson chat: what it answers from, and every way it can fail.

No test here touches the network. ``chat.providers._post`` is replaced with a stand-in
that returns what the provider returned in the live run, or raises what it raised.
"""
import json
import urllib.error

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from lakhli.models import SavedSummary

from . import providers

User = get_user_model()
PASSWORD = "Fmty-2026-strong"
LESSON = (
    "البناء الضوئي هو العملية اللي بتصنع بيها النبتة غذاءها بنفسها. "
    "النبتة بتاخد الماء من التربة عن طريق الجذور، وبتاخد ثاني أكسيد الكربون من الهوا. "
    "الكلوروفيل هو الصبغة الخضراء اللي بتمتص ضوء الشمس جوه البلاستيدات الخضراء. "
    "الجلوكوز هو السكر اللي بتستخدمه النبتة في النمو وفي تخزين الطاقة. "
    "الأكسجين بيتطلع من الورقة للهوا كناتج ثانوي عن العملية."
)


def provider_reply(text="بتحصل في الأوراق جوه البلاستيدات الخضراء."):
    return {
        "candidates": [
            {"content": {"parts": [{"text": text}]}, "finishReason": "STOP"}
        ],
        "usageMetadata": {"promptTokenCount": 320, "candidatesTokenCount": 24},
    }


def http_error(code):
    return urllib.error.HTTPError(
        providers.ENDPOINT, code, "error", {"Content-Type": "application/json"}, None
    )


class ChatTestCase(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(email="asker@example.com", password=PASSWORD)
        self.other = User.objects.create_user(email="other-asker@example.com", password=PASSWORD)
        self.lesson = SavedSummary.objects.create(owner=self.user, title="البناء الضوئي", text=LESSON)
        self.client.force_login(self.user)

    def ask(self, question="فين بتحصل عملية البناء الضوئي؟", **extra):
        body = {"question": question}
        if "text" not in extra and "lesson_id" not in extra:
            body["lesson_id"] = self.lesson.id
        body.update(extra)
        return self.client.post(
            reverse("lesson_ask"), data=json.dumps(body), content_type="application/json"
        )


class AnswerTests(ChatTestCase):
    def setUp(self):
        super().setUp()
        self.calls = []

    def fake_post(self, url, headers, body, timeout):
        self.calls.append({"url": url, "headers": headers, "body": body, "timeout": timeout})
        return provider_reply()

    def test_an_arabic_question_is_answered_from_the_saved_summary(self):
        with self.settings(GEMINI_API_KEY="test-key"):
            providers._post = self.fake_post
            try:
                response = self.ask()
            finally:
                providers._post = _real_post
        self.assertEqual(response.status_code, 200)
        self.assertIn("البلاستيدات", response.json()["answer"])
        sent = self.calls[0]
        self.assertEqual(sent["url"], providers.ENDPOINT)
        self.assertEqual(sent["headers"]["x-goog-api-key"], "test-key")
        self.assertNotIn("key=", sent["url"])
        prompt = sent["body"]["contents"][0]["parts"][0]["text"]
        self.assertIn(LESSON[:40], prompt)
        self.assertIn("فين بتحصل", prompt)
        self.assertEqual(sent["body"]["system_instruction"]["parts"][0]["text"], providers.SYSTEM_PROMPT)
        self.assertEqual(sent["body"]["generationConfig"]["temperature"], 0.3)

    def test_the_lesson_text_can_come_from_the_page_instead(self):
        with self.settings(GEMINI_API_KEY="test-key"):
            providers._post = self.fake_post
            try:
                response = self.ask(text=LESSON)
            finally:
                providers._post = _real_post
        self.assertEqual(response.status_code, 200)
        self.assertIn(LESSON[:40], self.calls[0]["body"]["contents"][0]["parts"][0]["text"])

    def test_the_contract_path_also_answers_for_a_saved_summary(self):
        with self.settings(GEMINI_API_KEY="test-key"):
            providers._post = self.fake_post
            try:
                response = self.client.post(
                    reverse("lesson_ask_saved", args=[self.lesson.id]),
                    data=json.dumps({"question": "إيه هو الكلوروفيل؟"}),
                    content_type="application/json",
                )
            finally:
                providers._post = _real_post
        self.assertEqual(response.status_code, 200)
        self.assertIn("answer", response.json())

    def test_a_long_lesson_is_cut_and_the_prompt_says_so(self):
        big = LESSON * 60  # over the 20,000 character cap, under the request size cap
        with self.settings(GEMINI_API_KEY="test-key"):
            providers._post = self.fake_post
            try:
                response = self.ask(text=big)
            finally:
                providers._post = _real_post
        self.assertEqual(response.status_code, 200)
        prompt = self.calls[0]["body"]["contents"][0]["parts"][0]["text"]
        self.assertLess(len(prompt), 21_000)
        self.assertIn("اتقصّر", prompt)


class FailureTests(ChatTestCase):
    def test_a_missing_key_is_a_named_503_and_no_network_call(self):
        calls = []

        def never(url, headers, body, timeout):
            calls.append(url)
            return provider_reply()

        with self.settings(GEMINI_API_KEY=""):
            providers._post = never
            try:
                response = self.ask()
            finally:
                providers._post = _real_post
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["error"], "key_missing")
        self.assertEqual(response.json()["message"], "الشات مش متظبط على السيرفر لسه.")
        self.assertEqual(calls, [])

    def test_quota_is_retried_once_then_reported_as_busy(self):
        attempts = []

        def always_429(url, headers, body, timeout):
            attempts.append(1)
            raise http_error(429)

        with self.settings(GEMINI_API_KEY="test-key"):
            providers._post = always_429
            try:
                with self.settings():  # keep the settings override explicit
                    response = self.ask()
            finally:
                providers._post = _real_post
        self.assertEqual(len(attempts), 2)
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.json()["error"], "busy")

    def test_high_demand_once_then_a_good_answer(self):
        attempts = []

        def busy_then_ok(url, headers, body, timeout):
            attempts.append(1)
            if len(attempts) == 1:
                raise http_error(503)
            return provider_reply()

        with self.settings(GEMINI_API_KEY="test-key"):
            providers._post = busy_then_ok
            try:
                response = self.ask()
            finally:
                providers._post = _real_post
        self.assertEqual(len(attempts), 2)
        self.assertEqual(response.status_code, 200)

    def test_a_revoked_key_is_an_upstream_error_without_the_key_in_it(self):
        def forbidden(url, headers, body, timeout):
            raise http_error(403)

        with self.settings(GEMINI_API_KEY="test-key"):
            providers._post = forbidden
            try:
                response = self.ask()
            finally:
                providers._post = _real_post
        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.json()["error"], "upstream")
        self.assertNotIn("test-key", response.content.decode())

    def test_a_timeout_is_a_named_504(self):
        def slow(url, headers, body, timeout):
            raise TimeoutError("timed out")

        with self.settings(GEMINI_API_KEY="test-key"):
            providers._post = slow
            try:
                response = self.ask()
            finally:
                providers._post = _real_post
        self.assertEqual(response.status_code, 504)
        self.assertEqual(response.json()["error"], "timeout")

    def test_an_empty_answer_is_never_rendered_as_an_empty_bubble(self):
        with self.settings(GEMINI_API_KEY="test-key"):
            providers._post = lambda *args: {"candidates": [{"content": {"parts": [{"text": "  "}]}}]}
            try:
                response = self.ask()
            finally:
                providers._post = _real_post
        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.json()["error"], "upstream")

    def test_no_candidates_at_all_is_a_failure(self):
        with self.settings(GEMINI_API_KEY="test-key"):
            providers._post = lambda *args: {"candidates": []}
            try:
                response = self.ask()
            finally:
                providers._post = _real_post
        self.assertEqual(response.status_code, 502)


class InputTests(ChatTestCase):
    def test_an_empty_question_is_refused(self):
        response = self.ask(question="   ")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"], "question_required")

    def test_a_question_over_500_characters_is_refused(self):
        response = self.ask(question="س" * 501)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"], "question_too_long")

    def test_a_question_with_no_lesson_is_answered_as_a_general_question(self):
        """Nothing attached is not an error: it is a general question, asked on its own."""
        calls = []

        def fake_post(url, headers, body, timeout):
            calls.append(body)
            return provider_reply("باريس هي عاصمة فرنسا.")

        with self.settings(GEMINI_API_KEY="test-key"):
            providers._post = fake_post
            try:
                response = self.ask(lesson_id=None, question="إيه هي عاصمة فرنسا؟")
            finally:
                providers._post = _real_post
        self.assertEqual(response.status_code, 200, response.content)
        self.assertTrue(response.json()["answer"].strip())
        sent = calls[0]
        # the general prompt is used, and no lesson text is put in front of the question
        self.assertIn("معرفتك", sent["system_instruction"]["parts"][0]["text"])
        self.assertNotIn("نص الدرس", sent["contents"][0]["parts"][0]["text"])

    def test_a_tiny_pasted_text_is_refused(self):
        response = self.ask(text="البناء الضوئي مهم.")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"], "lesson_too_short")

    def test_another_persons_summary_is_a_404(self):
        theirs = SavedSummary.objects.create(owner=self.other, title="ملخص حد تاني", text=LESSON)
        by_id = self.ask(lesson_id=theirs.id)
        by_url = self.client.post(
            reverse("lesson_ask_saved", args=[theirs.id]),
            data=json.dumps({"question": "إيه ده؟"}),
            content_type="application/json",
        )
        self.assertEqual(by_id.status_code, 404)
        self.assertEqual(by_url.status_code, 404)

    def test_signing_out_is_not_enough(self):
        self.client.logout()
        response = self.ask(lesson_id=self.lesson.id)
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response["Location"])


class ThrottleTests(ChatTestCase):
    def test_the_twenty_first_question_in_an_hour_is_refused_without_a_provider_call(self):
        calls = []

        def counted(url, headers, body, timeout):
            calls.append(1)
            return provider_reply()

        with self.settings(GEMINI_API_KEY="test-key"):
            providers._post = counted
            try:
                for _ in range(20):
                    self.assertEqual(self.ask().status_code, 200)
                over = self.ask()
            finally:
                providers._post = _real_post
        self.assertEqual(len(calls), 20)
        self.assertEqual(over.status_code, 429)
        self.assertEqual(over.json()["error"], "throttled")

    def test_the_limit_is_per_account(self):
        with self.settings(GEMINI_API_KEY="test-key"):
            providers._post = lambda *args: provider_reply()
            try:
                for _ in range(20):
                    self.ask()
                self.client.force_login(self.other)
                SavedSummary.objects.create(owner=self.other, title="درس تاني", text=LESSON)
                response = self.client.post(
                    reverse("lesson_ask"),
                    data=json.dumps({"question": "إيه هو الجلوكوز؟", "text": LESSON}),
                    content_type="application/json",
                )
            finally:
                providers._post = _real_post
        self.assertEqual(response.status_code, 200)


class PageTests(ChatTestCase):
    def test_the_page_opens_for_the_owner(self):
        response = self.client.get(reverse("ask_page"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "chat/chat.js")

    def test_the_page_needs_a_signed_in_teacher(self):
        self.client.logout()
        response = self.client.get(reverse("ask_page"))
        self.assertEqual(response.status_code, 302)

    def test_nothing_about_the_provider_or_the_key_is_in_the_page(self):
        with self.settings(GEMINI_API_KEY="secret-test-key-123"):
            response = self.client.get(reverse("ask_page"))
        html = response.content.decode()
        for forbidden in ("secret-test-key-123", "generativelanguage", "gemini", "GEMINI", "x-goog-api-key"):
            self.assertNotIn(forbidden, html)

    def test_the_landing_links_to_the_chat_page(self):
        response = self.client.get(reverse("home"))
        self.assertContains(response, reverse("ask_page"))

    def test_the_lesson_list_only_holds_this_accounts_summaries(self):
        SavedSummary.objects.create(owner=self.other, title="ملخص حد تاني", text=LESSON)
        response = self.client.get(reverse("lesson_collection"))
        titles = [item["title"] for item in response.json()["lessons"]]
        self.assertIn("البناء الضوئي", titles)
        self.assertNotIn("ملخص حد تاني", titles)


_real_post = providers._post


class SavedChatTests(TestCase):
    """Every exchange is kept against the account, and only its owner can read it."""

    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(email="saver@example.com", password=PASSWORD)
        self.other = User.objects.create_user(email="other-saver@example.com", password=PASSWORD)
        self.client.force_login(self.user)

    def ask(self, question="إيه هي عاصمة فرنسا؟", **extra):
        body = {"question": question}
        body.update(extra)
        with self.settings(GEMINI_API_KEY="test-key"):
            providers._post = lambda url, headers, payload, timeout: provider_reply("باريس.")
            try:
                return self.client.post(
                    reverse("lesson_ask"), data=json.dumps(body), content_type="application/json"
                )
            finally:
                providers._post = _real_post

    def test_a_question_creates_a_thread_with_both_messages(self):
        from .models import ChatMessage, ChatThread

        response = self.ask()
        self.assertEqual(response.status_code, 200, response.content)
        thread_id = response.json()["thread_id"]
        thread = ChatThread.objects.get(pk=thread_id, owner=self.user)
        self.assertEqual(thread.messages.count(), 2)
        self.assertEqual(thread.messages.first().role, ChatMessage.Role.USER)
        self.assertEqual(thread.messages.last().text, "باريس.")
        self.assertEqual(thread.messages.last().engine, providers.MODEL)

    def test_a_follow_up_stays_in_the_same_thread(self):
        from .models import ChatThread

        first = self.ask().json()
        second = self.ask("وعاصمة إيطاليا؟", thread_id=first["thread_id"]).json()
        self.assertEqual(second["thread_id"], first["thread_id"])
        self.assertEqual(ChatThread.objects.filter(owner=self.user).count(), 1)
        self.assertEqual(ChatThread.objects.get(pk=first["thread_id"]).messages.count(), 4)

    def test_the_list_shows_only_my_threads(self):
        self.ask()
        other_client = self.client_class()
        other_client.force_login(self.other)
        self.assertEqual(other_client.get(reverse("chat_threads")).json()["threads"], [])

    def test_another_account_cannot_open_my_thread(self):
        thread_id = self.ask().json()["thread_id"]
        other_client = self.client_class()
        other_client.force_login(self.other)
        self.assertEqual(other_client.get(reverse("chat_thread", args=[thread_id])).status_code, 404)
        blocked = other_client.post(
            reverse("lesson_ask"),
            data=json.dumps({"question": "ها؟", "thread_id": thread_id}),
            content_type="application/json",
        )
        self.assertEqual(blocked.status_code, 404)
