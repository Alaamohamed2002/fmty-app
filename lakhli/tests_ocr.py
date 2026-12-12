"""Photos and scanned PDFs, read offline with tesseract and the project's own data."""
import pathlib
import tempfile

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from . import ocr
from .models import Conversation, Message

User = get_user_model()
FIXTURES = pathlib.Path(__file__).parent / "tests_fixtures"
PASSWORD = "Fmty-2026-strong"

HAS_OCR = ocr.available()


def fixture(name):
    return (FIXTURES / name).read_bytes()


@override_settings()
class OcrTests(TestCase):
    @override_settings(FMTY_TESSDATA_DIR=pathlib.Path(tempfile.gettempdir()) / "no-tessdata-here")
    def test_without_language_data_it_says_so_instead_of_guessing(self):
        self.assertFalse(ocr.available())
        from . import processing

        with self.assertRaises(processing.OcrUnavailable):
            ocr.ocr_image_bytes(fixture("scan_ar.png"))

    def test_the_language_data_is_found_where_the_project_keeps_it(self):
        if not HAS_OCR:
            self.skipTest("tesseract or the language data is not installed here")
        self.assertEqual(ocr.missing_languages(), [])
        self.assertTrue((pathlib.Path(settings.FMTY_TESSDATA_DIR) / "ara.traineddata").is_file())

    def test_an_arabic_page_is_read(self):
        if not HAS_OCR:
            self.skipTest("tesseract or the language data is not installed here")
        text = ocr.ocr_image_bytes(fixture("scan_ar.png"))
        self.assertIn("البناء الضوئي", text)
        self.assertIn("الكلوروفيل", text)
        self.assertGreaterEqual(len(text.split()), 40)

    def test_an_english_page_is_read(self):
        if not HAS_OCR:
            self.skipTest("tesseract or the language data is not installed here")
        text = ocr.ocr_image_bytes(fixture("scan_en.png"))
        self.assertIn("Photosynthesis", text)


class OcrEndpointTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="ocr@example.com", password=PASSWORD, name="آلاء"
        )
        self.client.force_login(self.user)
        self.conversation = Conversation.objects.create(owner=self.user, title="")

    def post_files(self, names, pages=""):
        handles = [open(FIXTURES / name, "rb") for name in names]
        try:
            return self.client.post(
                reverse("lakhli_messages", args=[self.conversation.pk]),
                {"file": handles, "pages": pages, "length": "medium"},
            )
        finally:
            for handle in handles:
                handle.close()

    def test_a_photo_of_an_arabic_page_becomes_a_summary(self):
        if not HAS_OCR:
            self.skipTest("tesseract or the language data is not installed here")
        response = self.post_files(["scan_ar.png"])
        self.assertEqual(response.status_code, 201, response.content[:300])
        body = response.json()
        self.assertIn("البناء الضوئي", body["reply"]["text"])
        self.conversation.refresh_from_db()
        self.assertEqual(self.conversation.source_kind, Conversation.SourceKind.IMAGES)

    def test_a_photo_of_an_english_page_becomes_a_summary(self):
        if not HAS_OCR:
            self.skipTest("tesseract or the language data is not installed here")
        response = self.post_files(["scan_en.png"])
        self.assertEqual(response.status_code, 201)
        self.assertIn("Photosynthesis", response.json()["reply"]["text"])

    def test_several_photos_together(self):
        if not HAS_OCR:
            self.skipTest("tesseract or the language data is not installed here")
        response = self.post_files(["scan_ar.png", "scan_ar.png"])
        self.assertEqual(response.status_code, 201)
        self.assertIn("البناء الضوئي", response.json()["reply"]["text"])

    def test_a_scanned_pdf_falls_back_to_reading_the_pages(self):
        if not HAS_OCR:
            self.skipTest("tesseract or the language data is not installed here")
        response = self.post_files(["scan_ar.pdf"])
        self.assertEqual(response.status_code, 201, response.content[:300])
        self.assertIn("البناء الضوئي", response.json()["reply"]["text"])

    def test_a_scanned_english_pdf(self):
        if not HAS_OCR:
            self.skipTest("tesseract or the language data is not installed here")
        response = self.post_files(["scan_en.pdf"])
        self.assertEqual(response.status_code, 201)
        self.assertIn("Photosynthesis", response.json()["reply"]["text"])

    def test_a_blank_scanned_pdf_is_refused_with_a_reason(self):
        if not HAS_OCR:
            self.skipTest("tesseract or the language data is not installed here")
        response = self.post_files(["scan.pdf"])  # grey lines, no words
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"], "pdf_no_text")
        self.assertEqual(Message.objects.count(), 0)

    @override_settings(FMTY_TESSDATA_DIR=pathlib.Path(tempfile.gettempdir()) / "no-tessdata-here")
    def test_without_language_data_the_answer_is_a_clear_refusal(self):
        response = self.post_files(["scan_ar.png"])
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"], "ocr_unavailable")
        self.assertEqual(Message.objects.count(), 0)

    def test_nothing_is_written_to_disk(self):
        if not HAS_OCR:
            self.skipTest("tesseract or the language data is not installed here")
        before = {p for p in pathlib.Path(settings.BASE_DIR).rglob("*") if p.is_file()}
        self.post_files(["scan_ar.png"])
        after = {p for p in pathlib.Path(settings.BASE_DIR).rglob("*") if p.is_file()}
        self.assertEqual(before, after)

    def test_a_file_that_is_neither_photo_nor_pdf_is_refused(self):
        with open(pathlib.Path(settings.BASE_DIR) / "README.md", "rb") as handle:
            response = self.client.post(
                reverse("lakhli_messages", args=[self.conversation.pk]), {"file": handle}
            )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"], "unsupported_file")


class OcrCleanupTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="clean@example.com", password=PASSWORD, name="آلاء"
        )
        self.client.force_login(self.user)
        self.conversation = Conversation.objects.create(owner=self.user, title="")

    def test_no_temporary_rendering_folder_is_left_behind(self):
        if not HAS_OCR:
            self.skipTest("tesseract or the language data is not installed here")
        import tempfile

        before = set(pathlib.Path(tempfile.gettempdir()).glob("fmty-ocr-*"))
        with open(FIXTURES / "scan_ar.pdf", "rb") as handle:
            self.client.post(
                reverse("lakhli_messages", args=[self.conversation.pk]), {"file": handle}
            )
        after = set(pathlib.Path(tempfile.gettempdir()).glob("fmty-ocr-*"))
        self.assertEqual(before, after, "مفيش مجلد مؤقت بيفضل بعد الطلب")

    def test_the_refusal_does_not_describe_photos_as_unconnected(self):
        from . import processing

        message = processing.PdfNoText.message
        self.assertNotIn("مش متوصلة", message)
        self.assertIn("أوضح", message)
