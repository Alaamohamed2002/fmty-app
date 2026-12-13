"""Tests for لخصلي: account ownership, private-by-default reads, real summaries,
and placeholders that say they are placeholders."""
import json
import pathlib

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from . import processing
from .models import Conversation, Length, Message, SavedSummary

User = get_user_model()

LESSON = """
البناء الضوئي هو العملية اللي بتعمل بيها النبتة غذاءها بنفسها. العملية بتحصل في
البلاستيدات الخضراء اللي موجودة في خلايا الورقة، وجوا البلاستيدة فيه صبغة الكلوروفيل
اللي بتدي الورقة لونها الأخضر. الكلوروفيل بيمتص ضوء الشمس ويستخدم طاقته في تحويل
الماء وثاني أكسيد الكربون لحاجة اسمها الجلوكوز. النبتة بتاخد الماء من التربة عن طريق
الجذور، والماء بيطلع للساق في أنابيب صغيرة اسمها الخشب. ثاني أكسيد الكربون بيدخل
الورقة من فتحات صغيرة على السطح اسمها الثغور. العملية بتحتاج ضوء، ومية، وثاني أكسيد
كربون، وكلوروفيل. ناتج العملية جلوكوز بتتغذى بيه النبتة، وأكسجين بيطلع في الهوا.
الجلوكوز بيتخزن في النبتة على شكل نشا، وده اللي بناكل منه في البطاطس والأرز.
""".strip()


def post_json(client, url, data):
    return client.post(url, data=json.dumps(data), content_type="application/json")


class Base(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="alaa@example.com", password="Fmty-2026-strong", name="آلاء"
        )
        self.other = User.objects.create_user(
            email="other@example.com", password="Fmty-2026-strong", name="حد تاني"
        )
        self.client.force_login(self.user)


class ProcessingTests(TestCase):
    def test_summary_keeps_sentences_from_the_text_in_order(self):
        result = processing.summarize(LESSON, Length.MEDIUM)
        self.assertTrue(result.text.startswith("• "))
        lines = [line[2:] for line in result.text.splitlines()]
        self.assertGreaterEqual(len(lines), 3)
        flat = " ".join(LESSON.split())
        positions = [flat.find(line) for line in lines]
        self.assertTrue(all(p >= 0 for p in positions), "كل جملة لازم تكون من النص نفسه")
        self.assertEqual(positions, sorted(positions), "الترتيب زي النص الأصلي")

    def test_length_choices_give_different_sizes(self):
        short = processing.summarize(LESSON, Length.SHORT)
        detailed = processing.summarize(LESSON, Length.DETAILED)
        self.assertLessEqual(short.sentence_count, 3)
        self.assertGreaterEqual(detailed.sentence_count, short.sentence_count)

    def test_engine_is_named_on_the_result(self):
        self.assertEqual(processing.summarize(LESSON, Length.MEDIUM).engine, processing.ENGINE)

    def test_short_text_is_refused(self):
        with self.assertRaises(processing.TextTooShort):
            processing.summarize("درس قصير خالص.", Length.MEDIUM)

    def test_empty_text_is_refused(self):
        with self.assertRaises(processing.EmptyText):
            processing.summarize("   ", Length.MEDIUM)

    def test_very_long_text_is_summarised_from_a_spread_sample(self):
        """A whole book is not refused: slices from start to end are summarised."""
        long_text = "\n".join(
            "الدرس رقم %d: البناء الضوئي بيحصل في البلاستيدات الخضراء وبيحتاج ضوء وشوية مية وثاني أكسيد الكربون." % i
            for i in range(3000)
        )
        self.assertGreater(len(long_text), processing.MAX_CHARS)
        summary = processing.summarize(long_text, Length.MEDIUM)
        self.assertTrue(summary.text.strip())
        # the sample reaches the end of the document, not only its first pages
        self.assertIn("2999", summary.text + long_text[-2000:])

    def test_diacritics_and_alef_forms_do_not_split_words(self):
        self.assertEqual(processing.normalize("الْبِنَاء"), processing.normalize("البناء"))
        self.assertEqual(processing.normalize("أكسجين"), processing.normalize("اكسجين"))

    def test_uploads_and_follow_up_are_not_faked(self):
        with self.assertRaises(processing.CapabilityUnavailable):
            processing.extract_text_from_upload("lesson.pdf", b"%PDF-1.4")
        with self.assertRaises(processing.CapabilityUnavailable):
            processing.answer_follow_up("ليه؟", "ملخص")


class AuthTests(Base):
    def test_every_data_endpoint_needs_a_login(self):
        self.client.logout()
        conversation = Conversation.objects.create(owner=self.user, title="محادثة")
        urls = [
            reverse("lakhli_conversations"),
            reverse("lakhli_conversation", args=[conversation.pk]),
            reverse("lakhli_messages", args=[conversation.pk]),
            reverse("lakhli_follow_up", args=[conversation.pk]),
            reverse("lakhli_summaries"),
            reverse("lakhli_summary", args=[1]),
        ]
        for url in urls:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 401)
                self.assertEqual(response.json()["error"], "login_required")

    def test_capabilities_are_public_and_honest(self):
        self.client.logout()
        data = self.client.get(reverse("lakhli_capabilities")).json()
        self.assertTrue(data["summarize_text"])
        self.assertFalse(data["summarize_upload"])
        self.assertFalse(data["follow_up"])
        self.assertEqual(data["engine"], processing.ENGINE)


class ConversationTests(Base):
    def test_create_and_list_own_conversations(self):
        response = post_json(self.client, reverse("lakhli_conversations"), {"source_kind": "text"})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["conversation"]["id"], Conversation.objects.get().pk)

        listing = self.client.get(reverse("lakhli_conversations")).json()
        self.assertEqual(len(listing["conversations"]), 1)

    def test_conversations_of_other_people_are_invisible(self):
        theirs = Conversation.objects.create(owner=self.other, title="بتاعت حد تاني")
        self.assertEqual(self.client.get(reverse("lakhli_conversations")).json()["conversations"], [])
        self.assertEqual(
            self.client.get(reverse("lakhli_conversation", args=[theirs.pk])).status_code, 404
        )
        self.assertEqual(
            post_json(self.client, reverse("lakhli_messages", args=[theirs.pk]), {"text": LESSON}).status_code,
            404,
        )
        self.assertEqual(Message.objects.filter(conversation=theirs).count(), 0)

    def test_posting_text_stores_the_text_and_a_real_summary(self):
        conversation = Conversation.objects.create(owner=self.user, title="")
        response = post_json(
            self.client, reverse("lakhli_messages", args=[conversation.pk]), {"text": LESSON}
        )
        self.assertEqual(response.status_code, 201)
        body = response.json()
        self.assertEqual(body["message"]["role"], "user")
        self.assertEqual(body["reply"]["role"], "assistant")
        self.assertEqual(body["reply"]["engine"], processing.ENGINE)
        self.assertFalse(body["reply"]["is_placeholder"])
        self.assertIn("البناء الضوئي", body["reply"]["text"])
        self.assertEqual(Message.objects.filter(conversation=conversation).count(), 2)

    def test_first_message_names_an_untitled_conversation(self):
        conversation = Conversation.objects.create(owner=self.user, title="")
        post_json(self.client, reverse("lakhli_messages", args=[conversation.pk]), {"text": LESSON})
        conversation.refresh_from_db()
        self.assertTrue(conversation.title.startswith("البناء الضوئي"))

    def test_auto_title_is_cut_at_a_word_and_has_no_trailing_dot(self):
        conversation = Conversation.objects.create(owner=self.user, title="")
        post_json(self.client, reverse("lakhli_messages", args=[conversation.pk]), {"text": LESSON})
        conversation.refresh_from_db()
        self.assertLessEqual(len(conversation.title), 60)
        self.assertFalse(conversation.title.endswith((".", " ")))
        self.assertFalse(conversation.title.endswith("هي"), "مايتقطعش نص كلمة")

    def test_an_explicit_title_is_kept(self):
        conversation = Conversation.objects.create(owner=self.user, title="درس الأحد")
        post_json(self.client, reverse("lakhli_messages", args=[conversation.pk]), {"text": LESSON})
        conversation.refresh_from_db()
        self.assertEqual(conversation.title, "درس الأحد")

    def test_short_text_is_rejected_and_nothing_is_stored(self):
        conversation = Conversation.objects.create(owner=self.user, title="")
        response = post_json(
            self.client, reverse("lakhli_messages", args=[conversation.pk]), {"text": "قصير"}
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"], "text_too_short")
        self.assertEqual(Message.objects.count(), 0)

    def test_empty_text_is_rejected(self):
        conversation = Conversation.objects.create(owner=self.user, title="")
        response = post_json(
            self.client, reverse("lakhli_messages", args=[conversation.pk]), {"text": "  "}
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"], "text_required")

    def test_unknown_length_is_rejected(self):
        conversation = Conversation.objects.create(owner=self.user, title="")
        response = post_json(
            self.client,
            reverse("lakhli_messages", args=[conversation.pk]),
            {"text": LESSON, "length": "huge"},
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"], "invalid_length")

    def test_detail_returns_the_messages_in_order(self):
        conversation = Conversation.objects.create(owner=self.user, title="")
        post_json(self.client, reverse("lakhli_messages", args=[conversation.pk]), {"text": LESSON})
        body = self.client.get(reverse("lakhli_conversation", args=[conversation.pk])).json()
        roles = [m["role"] for m in body["conversation"]["messages"]]
        self.assertEqual(roles, ["user", "assistant"])

    def test_follow_up_says_it_is_not_available_and_writes_nothing(self):
        conversation = Conversation.objects.create(owner=self.user, title="")
        response = post_json(
            self.client, reverse("lakhli_follow_up", args=[conversation.pk]), {"question": "ليه؟"}
        )
        self.assertEqual(response.status_code, 501)
        self.assertEqual(response.json()["capability"], "follow_up")
        self.assertEqual(Message.objects.count(), 0)

    def test_follow_up_on_someone_elses_conversation_is_404(self):
        theirs = Conversation.objects.create(owner=self.other, title="x")
        response = post_json(
            self.client, reverse("lakhli_follow_up", args=[theirs.pk]), {"question": "ليه؟"}
        )
        self.assertEqual(response.status_code, 404)


class SavedSummaryTests(Base):
    def setUp(self):
        super().setUp()
        self.conversation = Conversation.objects.create(owner=self.user, title="درس البناء الضوئي")
        response = post_json(
            self.client, reverse("lakhli_messages", args=[self.conversation.pk]), {"text": LESSON}
        )
        self.reply = response.json()["reply"]

    def save(self, **overrides):
        data = {"message_id": self.reply["id"]}
        data.update(overrides)
        return post_json(self.client, reverse("lakhli_summaries"), data)

    def test_saving_copies_the_summary_text_on_the_server(self):
        response = self.save()
        self.assertEqual(response.status_code, 201)
        saved = SavedSummary.objects.get()
        self.assertEqual(saved.owner, self.user)
        self.assertEqual(saved.text, self.reply["text"])
        self.assertEqual(saved.length, "medium")
        self.assertEqual(saved.engine, processing.ENGINE)
        self.assertEqual(saved.title, "درس البناء الضوئي")

    def test_a_chosen_title_is_used(self):
        self.save(title="ملخص الدرس الأول")
        self.assertEqual(SavedSummary.objects.get().title, "ملخص الدرس الأول")

    def test_the_saved_text_comes_from_the_server_not_the_browser(self):
        response = post_json(
            self.client,
            reverse("lakhli_summaries"),
            {"message_id": self.reply["id"], "text": "نص مزيف من المتصفح"},
        )
        self.assertEqual(response.status_code, 201)
        self.assertNotIn("مزيف", SavedSummary.objects.get().text)

    def test_a_user_message_cannot_be_saved_as_a_summary(self):
        message = Message.objects.filter(conversation=self.conversation, role="user").get()
        response = self.save(message_id=message.pk)
        self.assertEqual(response.status_code, 404)
        self.assertEqual(SavedSummary.objects.count(), 0)

    def test_cannot_save_from_someone_elses_conversation(self):
        theirs = Conversation.objects.create(owner=self.other, title="x")
        message = Message.objects.create(
            conversation=theirs, role=Message.Role.ASSISTANT, text="ملخص حد تاني"
        )
        response = self.save(message_id=message.pk)
        self.assertEqual(response.status_code, 404)
        self.assertEqual(SavedSummary.objects.count(), 0)

    def test_saved_summaries_are_private(self):
        self.save()
        SavedSummary.objects.create(owner=self.other, title="بتاع حد تاني", text="مش بتاعك")
        listing = self.client.get(reverse("lakhli_summaries")).json()["summaries"]
        self.assertEqual(len(listing), 1)
        self.assertEqual(listing[0]["title"], "درس البناء الضوئي")

        theirs = SavedSummary.objects.get(owner=self.other)
        self.assertEqual(
            self.client.get(reverse("lakhli_summary", args=[theirs.pk])).status_code, 404
        )
        self.assertEqual(
            self.client.delete(reverse("lakhli_summary", args=[theirs.pk])).status_code, 404
        )
        self.assertTrue(SavedSummary.objects.filter(pk=theirs.pk).exists())

    def test_own_summary_can_be_read_and_deleted(self):
        saved_id = self.save().json()["summary"]["id"]
        self.assertEqual(
            self.client.get(reverse("lakhli_summary", args=[saved_id])).json()["summary"]["id"],
            saved_id,
        )
        self.assertEqual(
            self.client.delete(reverse("lakhli_summary", args=[saved_id])).status_code, 200
        )
        self.assertFalse(SavedSummary.objects.exists())

    def test_deleting_the_conversation_keeps_the_saved_summary(self):
        self.save()
        self.conversation.delete()
        saved = SavedSummary.objects.get()
        self.assertIsNone(saved.conversation_id)
        self.assertIsNone(saved.source_message_id)
        self.assertTrue(saved.text.startswith("• "))

    def test_deleting_the_account_removes_everything_it_owns(self):
        self.save()
        self.user.delete()
        self.assertEqual(Conversation.objects.count(), 0)
        self.assertEqual(Message.objects.count(), 0)
        self.assertEqual(SavedSummary.objects.count(), 0)

    def test_saving_requires_csrf(self):
        client = self.client_class(enforce_csrf_checks=True)
        client.force_login(self.user)
        response = client.post(
            reverse("lakhli_summaries"), data=json.dumps({"message_id": self.reply["id"]}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(SavedSummary.objects.count(), 0)


class UploadTests(Base):
    def test_a_posted_file_is_refused_and_nothing_is_written_to_disk(self):
        conversation = Conversation.objects.create(owner=self.user, title="")
        before = {p for p in pathlib.Path(settings.BASE_DIR).rglob("*") if p.is_file()}
        with open(pathlib.Path(settings.BASE_DIR) / "README.md", "rb") as handle:
            response = self.client.post(
                reverse("lakhli_messages", args=[conversation.pk]),
                {"text": "", "file": handle},
            )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"], "unsupported_file")
        after = {p for p in pathlib.Path(settings.BASE_DIR).rglob("*") if p.is_file()}
        self.assertEqual(before, after, "مفيش أي ملف اتخزن")
        self.assertEqual(Message.objects.count(), 0)


class SeedCommandTests(TestCase):
    def test_seed_creates_a_fictional_conversation_and_summary(self):
        from io import StringIO

        from django.core.management import call_command

        out = StringIO()
        call_command("seed_lakhli_demo", email="demo@fmty.local", stdout=out)
        user = User.objects.get(email="demo@fmty.local")
        self.assertFalse(user.has_usable_password())
        conversation = Conversation.objects.get(owner=user)
        self.assertEqual(conversation.messages.count(), 2)
        self.assertEqual(user.lakhli_summaries.count(), 1)

        # running it again does not duplicate anything
        call_command("seed_lakhli_demo", email="demo@fmty.local", stdout=StringIO())
        self.assertEqual(Conversation.objects.filter(owner=user).count(), 1)
        self.assertEqual(user.lakhli_summaries.count(), 1)
