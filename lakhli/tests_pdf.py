"""Digital PDF reading: selected pages, both languages, and honest refusals."""
import pathlib
import unicodedata

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from . import extraction, processing
from .models import Conversation, Message

User = get_user_model()
FIXTURES = pathlib.Path(__file__).parent / "tests_fixtures"
PASSWORD = "Fmty-2026-strong"


def fixture(name):
    return (FIXTURES / name).read_bytes()


class ParsePagesTests(TestCase):
    def test_ranges_and_commas(self):
        self.assertEqual(extraction.parse_pages("3,4,5-6"), [3, 4, 5, 6])
        self.assertEqual(extraction.parse_pages("١"), [1])  # Arabic-Indic digits are accepted
        self.assertEqual(extraction.parse_pages(""), None)
        self.assertEqual(extraction.parse_pages("3,3,3"), [3])
        self.assertEqual(extraction.parse_pages(["2", "5"]), [2, 5])


class ExtractTests(TestCase):
    def test_arabic_pdf_all_pages(self):
        text, used = extraction.extract_pdf_text(fixture("lesson.pdf"))
        self.assertEqual(used, [1, 2, 3])
        self.assertIn("البناء الضوئي", text)
        # presentation forms from the printer are normalised back to normal letters
        self.assertNotIn("\ufe91", text)
        self.assertEqual(text, unicodedata.normalize("NFKC", text))

    def test_arabic_pdf_selected_pages_only(self):
        text, used = extraction.extract_pdf_text(fixture("lesson.pdf"), [2])
        self.assertEqual(used, [2])
        self.assertIn("ناتج العملية", text)          # page 2
        self.assertNotIn("حطينا نبتة", text)          # that is page 3
        first, _ = extraction.extract_pdf_text(fixture("lesson.pdf"), [1])
        self.assertNotIn("ناتج العملية", first)

    def test_english_pdf(self):
        text, used = extraction.extract_pdf_text(fixture("lesson_en.pdf"))
        self.assertEqual(used, [1, 2])
        self.assertIn("Photosynthesis", text)
        self.assertIn("chlorophyll", text)

    def test_a_page_of_pictures_is_refused(self):
        with self.assertRaises(processing.PdfNoText):
            extraction.extract_pdf_text(fixture("scan.pdf"))

    def test_a_page_number_that_does_not_exist(self):
        with self.assertRaises(processing.PdfUnreadable):
            extraction.extract_pdf_text(fixture("lesson.pdf"), [9])

    def test_a_file_that_is_not_a_pdf(self):
        with self.assertRaises(processing.PdfUnreadable):
            extraction.extract_pdf_text(b"not a pdf at all")

    def test_too_large(self):
        with self.assertRaises(processing.PdfTooLarge):
            extraction.extract_pdf_text(b"x" * (extraction.MAX_BYTES + 1))

    def test_too_many_selected_pages(self):
        with self.assertRaises(processing.PdfTooManyPages):
            extraction.extract_pdf_text(
                fixture("lesson.pdf"), list(range(1, extraction.MAX_PAGES_SELECTED + 2))
            )


ENGLISH_LESSON = (
    "Photosynthesis is the process plants use to make their own food. It happens in the "
    "chloroplasts inside the leaf cells, and the green pigment chlorophyll inside them "
    "catches sunlight. Chlorophyll absorbs light energy and uses it to turn water and "
    "carbon dioxide into glucose."
)


class PdfEndpointTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="alaa@example.com", password=PASSWORD, name="آلاء"
        )
        self.client.force_login(self.user)
        self.conversation = Conversation.objects.create(owner=self.user, title="")

    def upload(self, name, pages=""):
        with open(FIXTURES / name, "rb") as handle:
            return self.client.post(
                reverse("lakhli_messages", args=[self.conversation.pk]),
                {"file": handle, "pages": pages, "length": "medium"},
            )

    def test_an_arabic_pdf_becomes_a_real_summary(self):
        response = self.upload("lesson.pdf")
        self.assertEqual(response.status_code, 201, response.content[:200])
        body = response.json()
        self.assertIn("البناء الضوئي", body["reply"]["text"])
        self.assertEqual(body["reply"]["engine"], processing.ENGINE)
        self.conversation.refresh_from_db()
        self.assertEqual(self.conversation.source_kind, Conversation.SourceKind.PDF)
        self.assertEqual(Message.objects.filter(conversation=self.conversation).count(), 2)

    @property
    def english_lesson(self):
        return ENGLISH_LESSON

    def test_an_english_pdf_becomes_a_summary_too(self):
        """An English lesson gives an English summary that quotes the lesson itself.

        Not a fixed word: the running title is stripped now, so which sentences score
        highest is honest to the text rather than to a repeated header.
        """
        response = self.upload("lesson_en.pdf")
        self.assertEqual(response.status_code, 201)
        summary = response.json()["reply"]["text"]
        self.assertTrue(summary.strip())
        self.assertFalse(
            any("\u0600" <= ch <= "\u06ff" for ch in summary),
            "the English lesson must not come back in Arabic",
        )
        lesson_words = {word.lower() for word in self.english_lesson.split() if len(word) > 6}
        summary_words = {word.lower() for word in summary.split() if len(word) > 6}
        self.assertTrue(lesson_words & summary_words, "the summary must quote the lesson")

    def test_selected_pages_are_the_only_ones_read(self):
        response = self.upload("lesson.pdf", pages="2")
        self.assertEqual(response.status_code, 201)
        summary = response.json()["reply"]["text"]
        self.assertIn("ناتج العملية", summary)
        self.assertNotIn("حطينا نبتة", summary)

    def test_a_scanned_pdf_is_refused_with_a_reason(self):
        response = self.upload("scan.pdf")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"], "pdf_no_text")
        self.assertIn("مقدرناش نقرا", response.json()["message"])
        self.assertEqual(Message.objects.count(), 0)

    def test_an_image_with_no_words_in_it_is_refused(self):
        # an icon has no text to read; the answer names that, it does not invent a summary
        response = self.client.post(
            reverse("lakhli_messages", args=[self.conversation.pk]),
            {"file": open(pathlib.Path(settings.BASE_DIR) / "static" / "favicon-32.png", "rb")},
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn(response.json()["error"], {"pdf_no_text", "ocr_unavailable"})

    def test_nothing_is_written_to_disk(self):
        before = {p for p in pathlib.Path(settings.BASE_DIR).rglob("*") if p.is_file()}
        self.upload("lesson.pdf")
        after = {p for p in pathlib.Path(settings.BASE_DIR).rglob("*") if p.is_file()}
        self.assertEqual(before, after)

    def test_another_account_cannot_upload_into_my_conversation(self):
        other = User.objects.create_user(email="o@example.com", password=PASSWORD, name="حد")
        client = self.client_class()
        client.force_login(other)
        with open(FIXTURES / "lesson.pdf", "rb") as handle:
            response = client.post(
                reverse("lakhli_messages", args=[self.conversation.pk]),
                {"file": handle, "length": "medium"},
            )
        self.assertEqual(response.status_code, 404)
        self.assertEqual(Message.objects.count(), 0)
