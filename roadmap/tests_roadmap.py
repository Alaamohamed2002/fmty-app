"""The roadmap page: matching, the content file, and the plain answer when nothing fits."""
import json

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from . import matching


class NormaliseTests(TestCase):
    def test_alef_and_ta_marbuta_and_ya_are_folded(self):
        self.assertEqual(matching.normalize("فرونت إند"), matching.normalize("فرونت اند"))
        self.assertEqual(matching.normalize("خطة"), matching.normalize("خطه"))
        self.assertEqual(matching.normalize("مصطفى"), matching.normalize("مصطفي"))

    def test_harakat_and_tatweel_do_not_change_the_match(self):
        self.assertEqual(matching.normalize("فَرُونْت"), "فرونت")
        self.assertEqual(matching.normalize("فرونـــت"), "فرونت")

    def test_english_is_case_folded(self):
        self.assertEqual(matching.normalize("Front-End"), "front-end")


class MatchTests(TestCase):
    def test_arabic_with_hamza_and_without_both_find_the_front_end_track(self):
        for query in ("فرونت اند", "فرونت إند", "الفرونت اند", "عايزة أذاكر فرونت اند"):
            track = matching.match(query)
            self.assertIsNotNone(track, query)
            self.assertEqual(track["id"], "frontend")

    def test_english_spellings_find_it_too(self):
        for query in ("frontend", "Front-End", "front end", "web dev", "Web Development"):
            track = matching.match(query)
            self.assertIsNotNone(track, query)
            self.assertEqual(track["id"], "frontend")

    def test_the_back_end_is_reachable_in_arabic_and_in_english(self):
        for query in (
            "باك اند",
            "باك إند",
            "الباك اند",
            "عايزة أذاكر باك اند",
            "backend",
            "Back-End",
            "back end",
            "Backend Developer",
            "django",
            "دجانجو",
        ):
            track = matching.match(query)
            self.assertIsNotNone(track, query)
            self.assertEqual(track["id"], "backend", query)

    def test_the_two_paths_do_not_swallow_each_other(self):
        self.assertEqual(matching.match("فرونت اند")["id"], "frontend")
        self.assertEqual(matching.match("باك اند")["id"], "backend")

    def test_the_arabic_phrase_for_web_development_finds_it(self):
        self.assertEqual(matching.match("تطوير الويب")["id"], "frontend")

    def test_something_else_finds_nothing_instead_of_the_nearest_thing(self):
        for query in ("طب", "محاسبة", "أريد أن أتعلم الطب", "chemistry"):
            self.assertIsNone(matching.match(query), query)

    def test_an_empty_query_matches_nothing(self):
        self.assertIsNone(matching.match(""))
        self.assertIsNone(matching.match("   "))


class ContentTests(TestCase):
    def test_every_step_is_numbered_once_and_in_order(self):
        for track in matching.tracks():
            orders = [step["order"] for step in track["steps"]]
            self.assertEqual(orders, sorted(orders), track["id"])
            self.assertEqual(len(orders), len(set(orders)), track["id"])
            self.assertEqual(orders, list(range(1, len(orders) + 1)), track["id"])

    def test_every_step_says_what_to_learn_and_what_to_build(self):
        for track in matching.tracks():
            for step in track["steps"]:
                self.assertTrue(step.get("name"), step)
                self.assertTrue(step.get("learn_ar"), step["name"])
                self.assertTrue(step.get("project_ar"), step["name"])
                self.assertTrue(step.get("resources"), step["name"])

    def test_every_resource_is_a_real_free_link(self):
        for track in matching.tracks():
            for step in track["steps"]:
                for resource in step["resources"]:
                    self.assertTrue(resource["url"].startswith("https://"), resource["url"])
                    self.assertIn(resource["lang"], ("ar", "en"), resource["url"])
                    self.assertTrue(resource.get("title_ar"), resource["url"])
                    self.assertTrue(resource.get("provider"), resource["url"])
                    self.assertTrue(resource.get("free", False), resource["url"])

    def test_the_file_says_when_the_links_were_checked(self):
        data = matching.load_tracks()
        self.assertEqual(data["schema_version"], 1)
        self.assertTrue(data["updated_at"])
        self.assertIn("اتأكد", data["notes_ar"])

    def test_adding_a_track_is_only_data(self):
        # the loader reads whatever the file holds; nothing in the code names a track
        import inspect

        source = inspect.getsource(matching)
        self.assertNotIn("frontend", source)
        self.assertNotIn("HTML", source)


class EndpointTests(TestCase):
    def post(self, **body):
        return self.client.post(
            reverse("roadmap_match"), data=json.dumps(body), content_type="application/json"
        )

    def test_a_match_returns_the_whole_path_in_order(self):
        response = self.post(query="فرونت اند")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["matched"])
        track = data["track"]
        self.assertEqual(track["name_ar"], "الفرونت إند")
        self.assertEqual([step["order"] for step in track["steps"]], list(range(1, 8)))
        self.assertEqual(track["steps"][0]["name"], "HTML")
        self.assertEqual(track["steps"][-1]["name"], "Next.js")
        for step in track["steps"]:
            self.assertTrue(step["resources"][0]["url"].startswith("https://"))

    def test_no_match_lists_what_exists(self):
        response = self.post(query="طب")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertFalse(data["matched"])
        self.assertEqual([track["id"] for track in data["tracks"]], ["frontend", "backend"])
        self.assertIn("مفيش مسار", data["message"])
        self.assertFalse(data["can_generate"])

    def test_each_subject_is_offered_once_without_its_aliases(self):
        data = self.post(query="طب").json()
        labels = [track["name_ar"] for track in data["tracks"]]
        self.assertEqual(len(labels), len(set(labels)))
        self.assertEqual(len(labels), len(matching.tracks()))
        for track in data["tracks"]:
            self.assertNotIn("keywords", track)

    def test_a_signed_in_visitor_is_told_a_custom_path_can_be_built(self):
        user = get_user_model().objects.create_user(email="roadmap-page@example.com", password="Fmty-2026-strong")
        self.client.force_login(user)
        data = self.post(query="الطب البيطري").json()
        self.assertFalse(data["matched"])
        self.assertTrue(data["can_generate"])

    def test_an_empty_query_is_refused(self):
        response = self.post(query="  ")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"], "query_required")

    def test_a_plain_form_post_works_too(self):
        response = self.client.post(reverse("roadmap_match"), {"query": "frontend"})
        self.assertTrue(response.json()["matched"])


class PageTests(TestCase):
    def test_the_page_is_public_and_needs_no_account(self):
        response = self.client.get(reverse("roadmap_page"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "roadmap/roadmap.js")
        self.assertContains(response, matching.load_tracks()["updated_at"])

    def test_the_landing_card_points_at_the_roadmap_and_no_longer_says_soon(self):
        response = self.client.get(reverse("home"))
        html = response.content.decode()
        self.assertIn(f'href="{reverse("roadmap_page")}"', html)
        self.assertNotIn('<h3>خطة المذاكرة</h3><span class="soon">', html)
