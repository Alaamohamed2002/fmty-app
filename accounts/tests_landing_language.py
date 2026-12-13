"""The landing page and the form errors, in both languages.

The landing page is translated by static/landing-i18n.js, so the guard here is that every
Arabic word on that page has an English counterpart in that file. If someone adds a line
to the page and forgets the translation, this test fails instead of the English view
quietly showing Arabic.
"""
import pathlib
import re

from django.test import TestCase
from django.urls import reverse

from accounts.templatetags.error_i18n import en_error

ROOT = pathlib.Path(__file__).resolve().parent.parent
HOME = ROOT / "templates" / "home.html"
LANDING_JS = ROOT / "static" / "landing-i18n.js"
ARABIC = re.compile(r"[\u0600-\u06FF]")


class LandingTranslationTests(TestCase):
    def test_every_arabic_word_on_the_page_has_an_english_counterpart(self):
        page = HOME.read_text(encoding="utf-8")
        body = re.sub(r"<script.*?</script>", "", page, flags=re.S)
        script = LANDING_JS.read_text(encoding="utf-8")

        missing = []
        for text in re.findall(r">([^<>]+)<", body):
            text = text.strip()
            if not text or not ARABIC.search(text):
                continue
            if "{{" in text:
                continue
            if '<span data-lang="ar">' + text + '</span>' in body:
                # a word that sits beside something the person typed is switched by a
                # data-lang pair on the page itself, not by the dictionary
                continue
            if f"'{text}':" not in script and f'"{text}":' not in script:
                missing.append(text)
        self.assertEqual(missing, [])

    def test_the_page_carries_the_switch_and_the_script(self):
        page = HOME.read_text(encoding="utf-8")
        self.assertIn('id="lang-toggle"', page)
        self.assertIn("landing-i18n.js", page)
        # this page is translated by the dictionary inside that script, not by
        # data-lang pairs (the greeting that used one was removed on purpose)
        script = LANDING_JS.read_text(encoding="utf-8")
        self.assertIn("'المميزات': 'Features'", script)

    def test_the_page_still_renders_in_arabic_by_default(self):
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "حضّر وذاكر")
        self.assertContains(response, "خطة اليوم")


class FormErrorTranslationTests(TestCase):
    def test_a_known_error_gets_its_english_wording(self):
        self.assertEqual(
            en_error("الإيميل أو الباسورد مش مظبوط. جرّب تاني."),
            "The email or the password is not right. Try again.",
        )
        self.assertEqual(
            en_error("الباسورد ده سهل تتوقعه. جرّب واحد أطول وفيه حروف وأرقام."),
            "That password is easy to guess. Try a longer one with letters and numbers.",
        )

    def test_an_unknown_message_is_left_alone(self):
        self.assertEqual(en_error("حاجة تانية خالص"), "حاجة تانية خالص")

    def test_every_message_in_the_forms_has_an_english_wording(self):
        from accounts import forms

        messages = [
            forms.MSG_EMAIL_REQUIRED, forms.MSG_EMAIL_INVALID, forms.MSG_EMAIL_TAKEN,
            forms.MSG_PASSWORD_REQUIRED, forms.MSG_PASSWORD_SHORT, forms.MSG_PASSWORD_WEAK,
            forms.MSG_NAME_REQUIRED, forms.MSG_NAME_SHORT, forms.MSG_LOGIN_FAILED,
        ]
        for message in messages:
            self.assertNotEqual(en_error(message), message, message)

    def test_the_auth_page_prints_both_languages_for_every_field_error(self):
        html = (ROOT / "templates" / "auth.html").read_text(encoding="utf-8")
        self.assertEqual(html.count("|en_error"), 7)
