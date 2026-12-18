"""Generated roadmaps: the model orders, the catalogue supplies the links.

Every model answer here is a stand-in. What is under test is our side: what we send,
what we keep, what we refuse, and that a second visit costs nothing.
"""
import json
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from . import cache_key, generator, models
from .models import Resource, Roadmap

User = get_user_model()
PASSWORD = "Fmty-2026-strong"


def reply(steps):
    return {
        "candidates": [
            {
                "content": {"parts": [{"text": json.dumps({"steps": steps}, ensure_ascii=False)}]},
                "finishReason": "STOP",
            }
        ],
        "usageMetadata": {"promptTokenCount": 410, "candidatesTokenCount": 180},
    }


@override_settings(GEMINI_API_KEY="test-key")
class GeneratedTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_resources", verbosity=0)

    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(email="roadmap@example.com", password=PASSWORD)
        self.client.force_login(self.user)
        self.calls = []
        self._real = generator._call

    def tearDown(self):
        generator._call = self._real

    def stub(self, steps):
        def fake(key, payload):
            self.calls.append(payload)
            return reply(steps)

        generator._call = fake

    def ask(self, track):
        return self.client.post(
            reverse("roadmap_generate"),
            data=json.dumps({"track": track}),
            content_type="application/json",
        )


class LinksAreRealTests(GeneratedTestCase):
    def test_a_curated_track_only_ever_links_to_verified_resources(self):
        front = list(Resource.objects.filter(is_active=True, topics__contains="frontend")[:5])
        self.stub(
            [
                {"order": index + 1, "title": f"خطوة {index + 1}", "goal": "هدف", "resource_id": resource.pk}
                for index, resource in enumerate(front)
            ]
        )
        response = self.ask("front-end")
        self.assertIn(response.status_code, (200, 201))
        data = response.json()
        self.assertTrue(4 <= len(data["steps"]) <= 10)
        known = set(Resource.objects.values_list("url", flat=True))
        for step in data["steps"]:
            self.assertIsNotNone(step["resource"], step["title"])
            self.assertIn(step["resource"]["url"], known)

    def test_the_prompt_always_carries_the_subject_that_was_typed(self):
        self.stub(
            [
                {"order": index + 1, "title": f"خطوة {index + 1}", "goal": "هدف", "resource_id": None}
                for index in range(4)
            ]
        )
        self.ask("الطب البيطري")
        prompt = self.calls[0]["contents"][0]["parts"][0]["text"]
        self.assertIn("الطب البيطري", prompt)

    def test_a_track_with_no_fitting_resource_is_never_offered_one(self):
        """A vet track must not be handed the front-end catalogue."""
        self.stub(
            [
                {"order": index + 1, "title": f"خطوة {index + 1}", "goal": "هدف", "resource_id": None}
                for index in range(4)
            ]
        )
        self.ask("الطب البيطري")
        catalogue = self.calls[0]["contents"][0]["parts"][0]["text"]
        self.assertIn("مفيش مصادر متاحة", catalogue)
        self.assertNotIn("elzero", catalogue)

    def test_a_track_with_no_curated_resources_still_renders_without_links(self):
        self.stub(
            [
                {"order": index + 1, "title": f"خطوة {index + 1}", "goal": "هدف", "resource_id": None}
                for index in range(5)
            ]
        )
        response = self.ask("الطب البيطري")
        self.assertEqual(response.status_code, 201)
        steps = response.json()["steps"]
        self.assertEqual(len(steps), 5)
        for step in steps:
            self.assertIsNone(step["resource"])

    def test_an_invented_resource_id_comes_out_as_null(self):
        self.stub(
            [
                {"order": 1, "title": "خطوة", "goal": "هدف", "resource_id": "999999"},
                {"order": 2, "title": "خطوة", "goal": "هدف", "resource_id": "https://fake.example/course"},
                {"order": 3, "title": "خطوة", "goal": "هدف", "resource_id": None},
                {"order": 4, "title": "خطوة", "goal": "هدف", "resource_id": ""},
            ]
        )
        response = self.ask("الطب البيطري")
        self.assertEqual(response.status_code, 201)
        for step in response.json()["steps"]:
            self.assertIsNone(step["resource"])

    def test_a_link_the_model_writes_itself_is_dropped_from_the_text(self):
        self.stub(
            [
                {"order": 1, "title": "شوفي https://fake.example هنا", "goal": "افتحي http://fake.example", "resource_id": None},
                {"order": 2, "title": "<b>خطوة</b>", "goal": "هدف", "resource_id": None},
                {"order": 3, "title": "خطوة", "goal": "هدف", "resource_id": None},
                {"order": 4, "title": "خطوة", "goal": "هدف", "resource_id": None},
            ]
        )
        steps = self.ask("الطب البيطري").json()["steps"]
        self.assertNotIn("http", steps[0]["title"])
        self.assertNotIn("http", steps[0]["goal"])
        self.assertNotIn("<b>", steps[1]["title"])
        self.assertEqual(steps[1]["title"], "خطوة")

    def test_one_resource_is_never_used_twice(self):
        resource = Resource.objects.filter(is_active=True, topics__contains="frontend").first()
        self.stub(
            [
                {"order": 1, "title": "خطوة ١", "goal": "هدف", "resource_id": resource.pk},
                {"order": 2, "title": "خطوة ٢", "goal": "هدف", "resource_id": resource.pk},
                {"order": 3, "title": "خطوة ٣", "goal": "هدف", "resource_id": None},
                {"order": 4, "title": "خطوة ٤", "goal": "هدف", "resource_id": None},
            ]
        )
        steps = self.ask("front-end").json()["steps"]
        self.assertIsNotNone(steps[0]["resource"])
        self.assertIsNone(steps[1]["resource"])


class CachingTests(GeneratedTestCase):
    def test_the_same_track_twice_costs_one_model_call(self):
        self.stub(
            [
                {"order": index + 1, "title": f"خطوة {index + 1}", "goal": "هدف", "resource_id": None}
                for index in range(4)
            ]
        )
        first = self.ask("الطب البيطري")
        second = self.ask("الطب البيطري")
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(Roadmap.objects.get().serve_count, 2)

    def test_the_english_spellings_share_one_roadmap(self):
        self.stub(
            [
                {"order": index + 1, "title": f"step {index + 1}", "goal": "goal", "resource_id": None}
                for index in range(4)
            ]
        )
        keys = {
            self.ask("Front End").json()["cache_key"],
            self.ask("front-end").json()["cache_key"],
            self.ask("frontend").json()["cache_key"],
        }
        self.assertEqual(len(keys), 1, keys)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(Roadmap.objects.count(), 1)

    def test_arabic_and_english_are_two_entries_because_the_titles_differ(self):
        """The contract says both things; the detailed rule wins here.

        Section 5: "the same track typed in Arabic and in English is two entries,
        because the step titles differ". Acceptance check 5 reads as if they share one.
        Serving Arabic-typed requests from an English-generated roadmap would answer
        Arabic questions with English step titles, so the two stay apart.
        """
        self.stub(
            [
                {"order": index + 1, "title": f"خطوة {index + 1}", "goal": "هدف", "resource_id": None}
                for index in range(4)
            ]
        )
        arabic = self.ask("فرونت اند").json()["cache_key"]
        english = self.ask("front end").json()["cache_key"]
        self.assertEqual(arabic.split("|")[0], english.split("|")[0])
        self.assertNotEqual(arabic, english)
        self.assertEqual(len(self.calls), 2)

    def test_a_changed_catalogue_regenerates_once(self):
        steps = [
            {"order": index + 1, "title": f"خطوة {index + 1}", "goal": "هدف", "resource_id": None}
            for index in range(4)
        ]
        self.stub(steps)
        self.ask("الطب البيطري")
        Resource.objects.filter(pk=Resource.objects.first().pk).update(is_active=False)
        self.ask("الطب البيطري")
        self.assertEqual(len(self.calls), 2)

    def test_an_old_roadmap_is_regenerated(self):
        steps = [
            {"order": index + 1, "title": f"خطوة {index + 1}", "goal": "هدف", "resource_id": None}
            for index in range(4)
        ]
        self.stub(steps)
        self.ask("الطب البيطري")
        Roadmap.objects.update(created_at=timezone.now() - timedelta(days=61))
        self.ask("الطب البيطري")
        self.assertEqual(len(self.calls), 2)


class RefusalTests(GeneratedTestCase):
    def test_a_short_track_is_refused(self):
        response = self.ask("a")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"], "track_required")

    def test_a_long_track_is_refused(self):
        response = self.ask("ط" * 81)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"], "track_too_long")

    def test_signing_out_is_refused(self):
        self.client.logout()
        response = self.ask("الطب البيطري")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["error"], "login_required")

    def test_a_model_answer_with_no_usable_steps_fails_twice_then_says_so(self):
        self.stub([])
        response = self.ask("الطب البيطري")
        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.json()["error"], "roadmap_failed")
        self.assertEqual(len(self.calls), 2)
        self.assertEqual(Roadmap.objects.count(), 0)

    def test_a_missing_key_is_a_named_503(self):
        with self.settings(GEMINI_API_KEY=""):
            response = self.ask("الطب البيطري")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["error"], "key_missing")

    def test_the_eleventh_new_roadmap_in_an_hour_is_refused(self):
        steps = [
            {"order": index + 1, "title": f"خطوة {index + 1}", "goal": "هدف", "resource_id": None}
            for index in range(4)
        ]
        self.stub(steps)
        for index in range(10):
            self.assertEqual(self.ask(f"موضوع رقم {index}").status_code, 201)
        over = self.ask("موضوع رقم ١١")
        self.assertEqual(over.status_code, 429)
        self.assertEqual(over.json()["error"], "throttled")

    def test_a_cache_hit_is_not_counted_against_the_hourly_limit(self):
        steps = [
            {"order": index + 1, "title": f"خطوة {index + 1}", "goal": "هدف", "resource_id": None}
            for index in range(4)
        ]
        self.stub(steps)
        for index in range(10):
            self.ask(f"موضوع رقم {index}")
        for _ in range(3):
            self.assertEqual(self.ask("موضوع رقم 0").status_code, 200)

    def test_an_empty_catalogue_still_builds_a_path_without_links(self):
        # the catalogue being empty used to refuse the whole request, which left the
        # tool dead for every subject that had no curated path of its own
        Resource.objects.update(is_active=False)
        self.stub(
            [
                {"order": index + 1, "title": f"خطوة {index + 1}", "goal": "هدف", "resource_id": None}
                for index in range(5)
            ]
        )
        response = self.ask("الطب البيطري")
        self.assertEqual(response.status_code, 201)
        data = response.json()
        self.assertEqual(len(data["steps"]), 5)
        for step in data["steps"]:
            self.assertIsNone(step["resource"])
        self.assertIn("مفيش مصادر متاحة", self.calls[0]["contents"][0]["parts"][0]["text"])

    def test_a_subject_with_no_curated_path_still_gets_one(self):
        self.stub(
            [
                {"order": index + 1, "title": f"خطوة {index + 1}", "goal": "هدف", "resource_id": None}
                for index in range(6)
            ]
        )
        response = self.ask("تحليل البيانات")
        self.assertEqual(response.status_code, 201)
        self.assertTrue(response.json()["generated"])


class ValidationTests(TestCase):
    def test_more_than_ten_steps_are_clamped_and_renumbered(self):
        answer = {"steps": [{"title": f"خطوة {index}", "goal": "", "resource_id": None} for index in range(14)]}
        steps, ok = generator.validate(answer, [])
        self.assertTrue(ok)
        self.assertEqual(len(steps), 10)
        self.assertEqual([step["order"] for step in steps], list(range(1, 11)))

    def test_fewer_than_four_steps_is_not_enough(self):
        answer = {"steps": [{"title": "خطوة", "goal": "", "resource_id": None} for _ in range(3)]}
        steps, ok = generator.validate(answer, [])
        self.assertFalse(ok)

    def test_a_step_with_no_title_is_dropped(self):
        answer = {
            "steps": [
                {"title": "  ", "goal": "هدف", "resource_id": None},
                {"title": "خطوة", "goal": "هدف", "resource_id": None},
                {"title": "خطوة", "goal": "هدف", "resource_id": None},
                {"title": "خطوة", "goal": "هدف", "resource_id": None},
                {"title": "خطوة", "goal": "هدف", "resource_id": None},
            ]
        }
        steps, ok = generator.validate(answer, [])
        self.assertTrue(ok)
        self.assertEqual(len(steps), 4)

    def test_titles_and_goals_are_cut_to_their_limits(self):
        answer = {
            "steps": [
                {"title": "ط" * 200, "goal": "ه" * 400, "resource_id": None}
                for _ in range(4)
            ]
        }
        steps, _ = generator.validate(answer, [])
        self.assertEqual(len(steps[0]["title"]), generator.TITLE_MAX)
        self.assertEqual(len(steps[0]["goal"]), generator.GOAL_MAX)

    def test_a_resource_that_was_not_offered_is_not_used(self):
        offered = Resource.objects.create(
            title="كورس", url="https://example.org/a", site="Example", verified_at="2026-12-12"
        )
        other = Resource.objects.create(
            title="تاني", url="https://example.org/b", site="Example", verified_at="2026-12-12"
        )
        answer = {"steps": [{"title": "خطوة", "goal": "", "resource_id": other.pk} for _ in range(4)]}
        steps, ok = generator.validate(answer, [offered])
        self.assertTrue(ok)
        self.assertIsNone(steps[0]["resource"])


class KeyScanTests(GeneratedTestCase):
    def test_nothing_about_the_provider_or_the_key_is_in_the_page_or_its_script(self):
        with self.settings(GEMINI_API_KEY="secret-roadmap-key-456"):
            html = self.client.get(reverse("roadmap_page")).content.decode()
        self.assertNotIn("secret-roadmap-key-456", html)
        for word in ("generativelanguage", "gemini", "GEMINI", "x-goog-api-key"):
            self.assertNotIn(word, html)
        script = open("static/roadmap/roadmap.js", encoding="utf-8").read()
        for word in ("generativelanguage", "gemini", "GEMINI", "x-goog-api-key", "secret-roadmap-key-456"):
            self.assertNotIn(word, script)


class CacheKeyTests(TestCase):
    def test_the_known_synonyms_share_a_slug(self):
        self.assertEqual(cache_key.slug("Front End"), "front-end")
        self.assertEqual(cache_key.slug("front-end"), "front-end")
        self.assertEqual(cache_key.slug("frontend"), "front-end")
        self.assertEqual(cache_key.slug("فرونت اند"), "front-end")
        self.assertEqual(cache_key.slug("الفرونت إند"), "front-end")

    def test_arabic_and_english_are_two_entries(self):
        self.assertNotEqual(cache_key.cache_key("front end"), cache_key.cache_key("فرونت اند"))

    def test_punctuation_and_extra_spaces_do_not_make_a_new_key(self):
        self.assertEqual(cache_key.cache_key("الطب   البيطري!"), cache_key.cache_key("الطب البيطري"))
