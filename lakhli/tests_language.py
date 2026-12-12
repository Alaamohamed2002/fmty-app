from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

User = get_user_model()

class LanguageContractTests(TestCase):
    """The bilingual UI follows the shared contract: fmty-lang, ar|en, fmty:lang."""

    def setUp(self):
        self.user = User.objects.create_user(
            email="lang@example.com", password="Fmty-2026-strong", name="آلاء"
        )
        self.client.force_login(self.user)

    def page(self):
        return self.client.get(reverse("lakhli_page"))

    def test_the_header_carries_the_language_control(self):
        response = self.page()
        self.assertContains(response, 'id="lang-toggle"')
        self.assertContains(response, 'class="ico globe"')
        self.assertContains(response, "lakhli/i18n.js")

    def test_the_page_starts_in_arabic(self):
        response = self.page()
        self.assertContains(response, '<html lang="ar" dir="rtl"')
        self.assertContains(response, 'data-lang="en" hidden')

    def test_the_note_is_written_in_both_languages(self):
        body = self.page().content.decode()
        self.assertIn('data-lang="ar"', body)
        self.assertIn('data-lang="en"', body)
        self.assertIn("text read from a photo can contain mistakes", body)
        self.assertIn("ممكن يكون فيه غلط", body)

    def test_the_shared_contract_is_in_the_script(self):
        import pathlib

        from django.conf import settings

        script = (pathlib.Path(settings.BASE_DIR) / "static" / "lakhli" / "i18n.js").read_text(
            encoding="utf-8"
        )
        self.assertIn("'fmty-lang'", script)
        self.assertIn("fmty:lang", script)
        self.assertIn("detail: { lang: lang }", script)
        self.assertIn("document.documentElement.dir", script)

    def test_lesson_text_and_summaries_are_not_translated(self):
        # the dictionary only holds interface words: no sentence from a lesson
        import pathlib

        from django.conf import settings

        script = (pathlib.Path(settings.BASE_DIR) / "static" / "lakhli" / "i18n.js").read_text(
            encoding="utf-8"
        )
        self.assertNotIn("البناء الضوئي", script)
        self.assertNotIn("الجلوكوز", script)
