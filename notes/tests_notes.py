"""نوتس: her notebook, and the button that saves a لخصلي summary into it."""
import json
import pathlib

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from notes.models import Note

User = get_user_model()
PASSWORD = "Fmty-2026-strong"
ROOT = pathlib.Path(__file__).resolve().parent.parent


class NoteTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="notes@example.com", password=PASSWORD, name="نوتة")
        self.client.force_login(self.user)

    def post(self, name, payload, **kwargs):
        return self.client.post(
            reverse(name, kwargs=kwargs), data=json.dumps(payload), content_type="application/json"
        )

    def test_the_page_needs_an_account(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse("notes_page")).status_code, 302)

    def test_the_page_opens_for_her_and_switches_language(self):
        body = self.client.get(reverse("notes_page")).content.decode()
        self.assertIn("النوتس", body)
        self.assertIn("Notes", body)
        self.assertIn("notes/api/", body)

    def test_she_writes_a_note_and_reads_it_back(self):
        created = self.post("notes_create", {"title": "أفكار درس بكرة", "body": "أبدأ بالمثال"})
        self.assertEqual(created.status_code, 201)
        listed = self.client.get(reverse("notes_list")).json()["notes"]
        self.assertEqual([note["title"] for note in listed], ["أفكار درس بكرة"])
        self.assertEqual(listed[0]["source"], "free")

    def test_a_note_needs_a_title(self):
        response = self.post("notes_create", {"title": "  ", "body": "حاجة"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"], "title_required")

    def test_editing_and_deleting(self):
        note = self.post("notes_create", {"title": "قديمة", "body": "نص"}).json()["note"]
        edited = self.post("notes_update", {"title": "جديدة", "body": "نص تاني"}, note_id=note["id"])
        self.assertEqual(edited.json()["note"]["title"], "جديدة")
        self.assertEqual(edited.json()["note"]["body"], "نص تاني")
        self.post("notes_delete", {}, note_id=note["id"])
        self.assertEqual(self.client.get(reverse("notes_list")).json()["notes"], [])

    def test_a_summary_note_keeps_the_lesson_name(self):
        created = self.post(
            "notes_create",
            {
                "title": "الخلية",
                "body": "الخلية: وحدة البناء",
                "source": "summary",
                "lesson": "الخلية",
            },
        ).json()["note"]
        self.assertEqual(created["source"], "summary")
        self.assertEqual(created["lesson"], "الخلية")

    def test_another_account_never_sees_her_notes(self):
        note = self.post("notes_create", {"title": "بتاعتي", "body": "نص"}).json()["note"]
        other = User.objects.create_user(email="other-notes@example.com", password=PASSWORD, name="تاني")
        self.client.force_login(other)
        self.assertEqual(self.client.get(reverse("notes_list")).json()["notes"], [])
        self.assertEqual(self.post("notes_update", {"title": "مسروقة"}, note_id=note["id"]).status_code, 404)
        self.assertEqual(self.post("notes_delete", {}, note_id=note["id"]).status_code, 404)
        self.client.force_login(self.user)
        self.assertEqual(len(self.client.get(reverse("notes_list")).json()["notes"]), 1)

    def test_the_lakhli_summary_carries_the_notes_button(self):
        script = (ROOT / "static" / "lakhli" / "lakhasly.js").read_text(encoding="utf-8")
        self.assertIn('data-act="notes"', script)
        self.assertIn('data-act="notes1"', script)
        self.assertIn("/notes/api/create/", script)
        self.assertIn("source: 'summary'", script)

    def test_the_landing_page_points_at_the_notebook(self):
        self.client.logout()
        self.client.force_login(self.user)
        body = self.client.get(reverse("home")).content.decode()
        self.assertIn(reverse("notes_page"), body)
