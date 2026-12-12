"""الرسائل الدينية and the games: the bundled text, the questions, and her own links."""
import json
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from . import adhkar, games, quran, seerah
from .models import BreakLink, PlayDay, streak_for

User = get_user_model()
PASSWORD = "Fmty-2026-strong"


class BundledTextTests(TestCase):
    def test_the_whole_mushaf_is_bundled(self):
        surahs = quran.load()["surahs"]
        self.assertEqual(len(surahs), 114)
        self.assertEqual(sum(len(s["ayahs"]) for s in surahs), 6236)
        for surah in surahs:
            for ayah in surah["ayahs"]:
                self.assertTrue(ayah["t"].strip())

    def test_the_source_is_recorded(self):
        source = quran.source()
        self.assertEqual(source["provider"], "api.alquran.cloud")
        self.assertIn("alquran.cloud", source["url"])
        self.assertEqual(source["ayahs"], 6236)

    def test_the_basmala_is_not_glued_to_the_first_ayah(self):
        self.assertNotEqual(quran.surah(2)["basmala"], "")
        self.assertFalse(quran.ayah(2, 1).startswith("بِسْمِ"))
        self.assertTrue(quran.ayah(2, 1).startswith("الٓم"))
        self.assertTrue(quran.ayah(18, 1).startswith("ٱلْحَمْدُ"))
        self.assertEqual(quran.basmala(2), quran.ayah(1, 1))
        self.assertEqual(quran.basmala(9), "")
        self.assertEqual(quran.basmala(1), "")

    def test_a_known_surah_reads_back(self):
        first = quran.surah(1)
        self.assertEqual(len(first["ayahs"]), 7)
        self.assertTrue(first["ayahs"][0]["t"].strip())
        self.assertTrue(quran.reference(1, 1))


class QuestionTests(TestCase):
    def test_complete_ayah_has_three_clear_options(self):
        question = games.complete_ayah()
        self.assertEqual(question["kind"], "complete")
        self.assertEqual(len(question["options"]), 3)
        self.assertEqual(len(set(question["options"])), 3)
        self.assertIn("﴿…﴾", question["display"])
        payload = games.signing.loads(question["token"], salt=games.SALT)
        self.assertIn(payload["answer"], question["options"])

    def test_complete_ayah_marks_the_right_word_and_refuses_another(self):
        question = games.complete_ayah()
        right = games.signing.loads(question["token"], salt=games.SALT)["answer"]
        self.assertTrue(games.mark(question["token"], right)[0])
        self.assertFalse(games.mark(question["token"], "كلمة-مش-موجودة")[0])

    def test_order_ayah_scrambles_real_words(self):
        question = games.order_ayah()
        self.assertEqual(question["kind"], "order")
        answer = games.signing.loads(question["token"], salt=games.SALT)["answer"]
        self.assertEqual(sorted(question["words"]), sorted(answer.split()))
        self.assertNotEqual(question["words"], answer.split())
        self.assertTrue(games.mark(question["token"], answer)[0])
        self.assertFalse(games.mark(question["token"], " ".join(reversed(answer.split())))[0])

    def test_a_tampered_token_is_refused(self):
        question = games.complete_ayah()
        with self.assertRaises(ValueError):
            games.mark(question["token"][:-3] + "abc", "أي حاجة")

    def test_the_daily_challenge_is_the_same_all_day(self):
        first = games.daily("daily:2026-12-12:1")
        second = games.daily("daily:2026-12-12:1")
        self.assertEqual([q["reference"] for q in first], [q["reference"] for q in second])
        self.assertEqual([q["kind"] for q in first], ["complete", "order"])


class PageTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="faith@example.com", password=PASSWORD, name="دين")
        self.client.force_login(self.user)

    def test_pages_need_an_account(self):
        self.client.logout()
        for name in ("faith_page", "games_page"):
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, 302)

    def test_the_section_has_its_four_tabs(self):
        html = self.client.get(reverse("faith_page")).content.decode()
        for tab in ("المصحف", "أذكار", "سيرة", "خدلك بريك"):
            self.assertIn(tab, html)
        self.assertIn("سورة", html)

    def test_a_surah_comes_back_with_its_ayahs(self):
        data = self.client.get(reverse("faith_surah", kwargs={"number": 112})).json()
        self.assertEqual(data["surah"]["number"], 112)
        self.assertEqual(len(data["surah"]["ayahs"]), 4)

    def test_a_missing_surah_is_a_404(self):
        self.assertEqual(self.client.get(reverse("faith_surah", kwargs={"number": 115})).status_code, 404)

    def test_the_games_page_loads(self):
        response = self.client.get(reverse("games_page"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "كمّل الآية")
        self.assertContains(response, "رتّبي الآية")
        self.assertContains(response, "استراحة")

    def test_the_landing_cards_point_at_both_pages(self):
        html = self.client.get(reverse("home")).content.decode()
        self.assertIn(reverse("faith_page"), html)
        self.assertIn(reverse("games_page"), html)
        self.assertNotIn('<h3>رسائل دينية لطيفة</h3><span class="soon">', html)
        self.assertNotIn('<h3>حاجة تسلّي</h3><span class="soon">', html)


class BreakLinkTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="links@example.com", password=PASSWORD, name="لينكات")
        self.client.force_login(self.user)

    def post(self, name, payload, **kwargs):
        return self.client.post(reverse(name, kwargs=kwargs), data=json.dumps(payload), content_type="application/json")

    def test_saving_a_link_and_reading_it_back(self):
        created = self.post("faith_break_add", {"title": "حلقة سيرة", "url": "https://example.com/ep1"})
        self.assertEqual(created.status_code, 201)
        listed = self.client.get(reverse("faith_break_links")).json()["links"]
        self.assertEqual([link["title"] for link in listed], ["حلقة سيرة"])

    def test_a_link_that_is_not_a_link_is_refused(self):
        response = self.post("faith_break_add", {"title": "حاجة", "url": "example.com"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"], "bad_url")

    def test_a_link_needs_a_name(self):
        response = self.post("faith_break_add", {"title": "  ", "url": "https://example.com"})
        self.assertEqual(response.status_code, 400)

    def test_deleting_and_another_account_never_seeing_it(self):
        created = self.post("faith_break_add", {"title": "بتاعي", "url": "https://example.com/x"}).json()["link"]
        other = User.objects.create_user(email="other-links@example.com", password=PASSWORD, name="تاني")
        self.client.force_login(other)
        self.assertEqual(self.client.get(reverse("faith_break_links")).json()["links"], [])
        self.assertEqual(self.post("faith_break_delete", {}, link_id=created["id"]).status_code, 404)
        self.client.force_login(self.user)
        self.assertEqual(self.post("faith_break_delete", {}, link_id=created["id"]).status_code, 200)
        self.assertEqual(self.client.get(reverse("faith_break_links")).json()["links"], [])


class StreakTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="streak@example.com", password=PASSWORD, name="ستريك")
        self.client.force_login(self.user)

    def post(self, name, payload):
        return self.client.post(reverse(name), data=json.dumps(payload), content_type="application/json")

    def test_no_play_no_streak(self):
        self.assertEqual(streak_for(self.user, timezone.localdate()), 0)

    def test_consecutive_days_count(self):
        today = timezone.localdate()
        for offset in (0, 1, 2):
            PlayDay.objects.create(owner=self.user, day=today - timedelta(days=offset))
        self.assertEqual(streak_for(self.user, today), 3)

    def test_a_gap_breaks_the_streak(self):
        today = timezone.localdate()
        PlayDay.objects.create(owner=self.user, day=today)
        PlayDay.objects.create(owner=self.user, day=today - timedelta(days=2))
        self.assertEqual(streak_for(self.user, today), 1)

    def test_finishing_the_daily_marks_the_day(self):
        data = self.client.get(reverse("games_daily")).json()
        answers = []
        for question in data["questions"]:
            right = games.signing.loads(question["token"], salt=games.SALT)["answer"]
            answers.append({"token": question["token"], "given": right})
        response = self.post("games_daily_finish", {"answers": answers})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["streak"], 1)
        self.assertTrue(PlayDay.objects.filter(owner=self.user, day=timezone.localdate()).exists())

    def test_a_wrong_answer_does_not_mark_the_day(self):
        data = self.client.get(reverse("games_daily")).json()
        answers = [{"token": question["token"], "given": "غلط"} for question in data["questions"]]
        response = self.post("games_daily_finish", {"answers": answers})
        self.assertEqual(response.status_code, 400)
        self.assertFalse(PlayDay.objects.filter(owner=self.user).exists())


class AdhkarTests(TestCase):
    """The adhkar come from the bundled book text, and a repeat count only when it is said."""

    def test_the_three_chapters_and_their_counts(self):
        chapters = adhkar.chapters()
        self.assertEqual(len(chapters), 3)
        self.assertEqual([len(c["items"]) for c in chapters], [8, 24, 13])
        self.assertEqual(sum(len(c["items"]) for c in chapters), 45)

    def test_every_item_has_text_and_a_reference(self):
        for chapter in adhkar.chapters():
            for item in chapter["items"]:
                self.assertTrue(item["text"].strip())
                self.assertTrue(item["footnotes"])
                self.assertTrue(item["url"].startswith("https://shamela.ws/"))

    def test_a_repeat_count_is_read_from_the_text(self):
        items = {item["number"]: item for chapter in adhkar.chapters() for item in chapter["items"]}
        self.assertEqual(items[66]["repeats"], 3)     # أستغفر الله (ثلاثاً)
        self.assertEqual(items[80]["repeats"], 4)     # أربع مرات
        self.assertEqual(items[83]["repeats"], 7)     # سبع مرات
        self.assertEqual(items[72]["repeats"], 10)    # عشر مرات
        self.assertEqual(items[96]["repeats"], 100)   # مائة مرة في اليوم

    def test_thirty_three_is_not_read_as_three(self):
        items = {item["number"]: item for chapter in adhkar.chapters() for item in chapter["items"]}
        self.assertEqual(items[69]["repeats"], 33)   # (ثلاثاً وثلاثين)

    def test_a_choice_of_two_counts_shows_none(self):
        items = {item["number"]: item for chapter in adhkar.chapters() for item in chapter["items"]}
        self.assertIsNone(items[92]["repeats"])      # عشر مرات، أو مرة واحدة
        self.assertIsNone(items[106]["repeats"])     # 33 and 34 in the same dhikr

    def test_a_dhikr_that_says_no_count_shows_none(self):
        items = {item["number"]: item for chapter in adhkar.chapters() for item in chapter["items"]}
        self.assertIsNone(items[68]["repeats"])

    def test_the_hadith_list(self):
        rows = adhkar.hadith_list()
        self.assertEqual(len(rows), 20)
        self.assertEqual(len({row["collection"] for row in rows}), 2)
        for row in rows:
            self.assertTrue(row["text"].strip())
            self.assertTrue(row["url"].startswith("https://sunnah.com/"))


class AdhkarPageTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="adhkar@example.com", password=PASSWORD, name="ذكر")
        self.client.force_login(self.user)

    def test_the_adhkar_tab_has_the_text_and_its_reference(self):
        body = self.client.get(reverse("faith_page")).content.decode()
        self.assertIn("أذكار الصباح والمساء", body)
        self.assertIn("أذكار النوم", body)
        self.assertIn("المكتبة الشاملة", body)
        self.assertIn("التكرار:", body)

    def test_the_seerah_tab_lists_the_hadith(self):
        body = self.client.get(reverse("faith_page")).content.decode()
        self.assertIn("أحاديث قصيرة", body)
        self.assertIn("Sahih al-Bukhari", body)
        self.assertIn("sunnah.com", body)

    def test_the_quran_text_carries_its_attribution_where_it_is_shown(self):
        faith = self.client.get(reverse("faith_page")).content.decode()
        self.assertIn("tanzil.net", faith)
        games_page = self.client.get(reverse("games_page")).content.decode()
        self.assertIn("tanzil.net", games_page)


class SeerahTests(TestCase):
    """The seerah list is built and waits for verified content; it never invents a story."""

    def setUp(self):
        self.user = User.objects.create_user(email="seerah@example.com", password=PASSWORD, name="سيرة")
        self.client.force_login(self.user)

    def test_the_twenty_entries_are_there_in_order(self):
        rows = seerah.stories()
        self.assertEqual(len(rows), 20)
        self.assertEqual(rows[0]["order"], 1)
        self.assertEqual(rows[-1]["title"], "حجة الوداع")
        for row in rows:
            self.assertTrue(row["title"] and row["text"] and row["when"])
            self.assertEqual(row["source"], "السيرة النبوية لابن هشام")
            self.assertTrue(row["page"])
            self.assertTrue(row["url"].startswith("https://shamela.ws/"))

    def test_the_page_shows_the_stories_with_their_source_line(self):
        body = self.client.get(reverse("faith_page")).content.decode()
        self.assertIn("حكايات من السيرة", body)
        self.assertIn("مولد النبي", body)
        self.assertIn("حجة الوداع", body)
        self.assertIn("السيرة النبوية لابن هشام", body)
        self.assertIn("أحاديث قصيرة", body)

    def test_an_entry_without_its_book_is_not_shown(self):
        fake = {"events": [
            {"order": 1, "title_ar": "عنوان للتجربة", "text_ar": "نص للتجربة", "when_ar": "سنة", "source": {"work": ""}},
            {"order": 2, "title_ar": "عنوان تاني للتجربة", "text_ar": "نص تاني", "when_ar": "سنة",
             "source": {"work": "كتاب للتجربة", "volume": 1, "page": 9}},
        ]}
        import unittest.mock as mock
        with mock.patch.object(seerah, "load", return_value=fake):
            rows = seerah.stories()
        self.assertEqual([row["title"] for row in rows], ["عنوان تاني للتجربة"])

    def test_the_source_of_the_content_is_written_down(self):
        meta = seerah.meta()
        self.assertEqual(meta["entries"], 20)
        self.assertEqual(meta["source_work"], "السيرة النبوية لابن هشام")


class AdhkarPageTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="adhkar@example.com", password=PASSWORD, name="ذكر")
        self.client.force_login(self.user)

    def test_the_adhkar_tab_has_the_text_and_its_reference(self):
        body = self.client.get(reverse("faith_page")).content.decode()
        self.assertIn("أذكار الصباح والمساء", body)
        self.assertIn("أذكار النوم", body)
        self.assertIn("المكتبة الشاملة", body)
        self.assertIn("التكرار:", body)

    def test_the_seerah_tab_lists_the_hadith(self):
        body = self.client.get(reverse("faith_page")).content.decode()
        self.assertIn("أحاديث قصيرة", body)
        self.assertIn("Sahih al-Bukhari", body)
        self.assertIn("sunnah.com", body)

    def test_the_quran_text_carries_its_attribution_where_it_is_shown(self):
        faith = self.client.get(reverse("faith_page")).content.decode()
        self.assertIn("tanzil.net", faith)
        games_page = self.client.get(reverse("games_page")).content.decode()
        self.assertIn("tanzil.net", games_page)

