"""ترتيب المهام: the column rules and the small API, tested.

The point of these tests is the rule Alaa asked for: a task whose deadline has passed
and that is still not done belongs in Overdue, never in its priority column.
"""
import json
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import BoardTask

User = get_user_model()
PASSWORD = "Fmty-2026-strong"


class BoardRuleTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="board@example.com", password=PASSWORD, name="بورد"
        )

    def make(self, **kwargs):
        defaults = {"owner": self.user, "title": "مهمة", "priority": BoardTask.HIGH}
        defaults.update(kwargs)
        return BoardTask.objects.create(**defaults)

    def test_open_task_without_deadline_sits_in_its_priority(self):
        task = self.make()
        self.assertFalse(task.is_overdue)
        self.assertEqual(task.column, "high")

    def test_past_deadline_and_not_done_moves_to_overdue(self):
        task = self.make(due=timezone.localdate() - timedelta(days=1))
        self.assertTrue(task.is_overdue)
        self.assertEqual(task.column, "overdue")

    def test_deadline_today_is_not_overdue(self):
        task = self.make(due=timezone.localdate())
        self.assertFalse(task.is_overdue)
        self.assertEqual(task.column, "high")

    def test_done_task_never_shows_as_overdue(self):
        task = self.make(due=timezone.localdate() - timedelta(days=3), done=True)
        self.assertFalse(task.is_overdue)
        self.assertEqual(task.column, "high")

    def test_future_deadline_stays_in_its_priority(self):
        task = self.make(due=timezone.localdate() + timedelta(days=2), priority=BoardTask.LOW)
        self.assertEqual(task.column, "low")


class BoardPageTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="board@example.com", password=PASSWORD, name="بورد"
        )

    def test_page_needs_a_signed_in_account(self):
        response = self.client.get(reverse("board_page"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response["Location"])

    def test_page_loads_for_her(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("board_page"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "ترتيب المهام")
        self.assertContains(response, "api/board/tasks/")

    def test_landing_card_points_at_the_board_and_has_no_badge(self):
        self.client.force_login(self.user)
        home = self.client.get(reverse("home")).content.decode()
        self.assertIn(reverse("board_page"), home)
        start = home.find(reverse("board_page"))
        card = home[start:start + 700]
        self.assertIn("ترتيب المهام", card)
        self.assertNotIn("قريبًا", card)


class BoardApiTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="board@example.com", password=PASSWORD, name="بورد"
        )
        self.client.force_login(self.user)

    def post(self, name, payload, **kwargs):
        return self.client.post(
            reverse(name, kwargs=kwargs),
            data=json.dumps(payload),
            content_type="application/json",
        )

    def test_create_then_list(self):
        response = self.post("board_create", {"title": "تصحيح الامتحان", "priority": "high"})
        self.assertEqual(response.status_code, 201)
        task_id = response.json()["task"]["id"]
        listed = self.client.get(reverse("board_tasks")).json()["tasks"]
        self.assertEqual([task["id"] for task in listed], [task_id])
        self.assertEqual(listed[0]["column"], "high")

    def test_create_needs_a_title(self):
        response = self.post("board_create", {"title": "   ", "priority": "low"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"], "title_required")

    def test_bad_priority_is_refused(self):
        response = self.post("board_create", {"title": "حاجة", "priority": "urgent"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"], "bad_priority")

    def test_bad_date_is_refused(self):
        response = self.post("board_create", {"title": "حاجة", "due": "31/12/2026"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"], "bad_due")

    def test_overdue_comes_back_as_overdue_over_the_api(self):
        yesterday = (timezone.localdate() - timedelta(days=1)).isoformat()
        response = self.post("board_create", {"title": "متأخرة", "priority": "medium", "due": yesterday})
        self.assertEqual(response.json()["task"]["column"], "overdue")

    def test_marking_done_moves_it_back_to_its_priority(self):
        yesterday = (timezone.localdate() - timedelta(days=1)).isoformat()
        created = self.post("board_create", {"title": "متأخرة", "priority": "medium", "due": yesterday}).json()["task"]
        updated = self.post("board_update", {"done": True}, task_id=created["id"])
        self.assertEqual(updated.json()["task"]["column"], "medium")

    def test_edit_title(self):
        created = self.post("board_create", {"title": "قديم", "priority": "low"}).json()["task"]
        updated = self.post("board_update", {"title": "جديد"}, task_id=created["id"])
        self.assertEqual(updated.json()["task"]["title"], "جديد")

    def test_delete(self):
        created = self.post("board_create", {"title": "تتحذف", "priority": "low"}).json()["task"]
        response = self.post("board_delete", {}, task_id=created["id"])
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.get(reverse("board_tasks")).json()["tasks"], [])

    def test_another_account_cannot_touch_her_tasks(self):
        created = self.post("board_create", {"title": "بتاعتي", "priority": "high"}).json()["task"]
        other = User.objects.create_user(email="other@example.com", password=PASSWORD, name="تاني")
        self.client.force_login(other)
        self.assertEqual(self.client.get(reverse("board_tasks")).json()["tasks"], [])
        self.assertEqual(self.post("board_update", {"title": "مسروقة"}, task_id=created["id"]).status_code, 404)
        self.assertEqual(self.post("board_delete", {}, task_id=created["id"]).status_code, 404)
        self.client.force_login(self.user)
        self.assertEqual(len(self.client.get(reverse("board_tasks")).json()["tasks"]), 1)

    def test_signed_out_calls_are_refused(self):
        self.client.logout()
        self.assertIn(self.client.get(reverse("board_tasks")).status_code, (302, 403))
        self.assertIn(self.post("board_create", {"title": "x"}).status_code, (302, 403))


class SharedTaskFieldsTests(TestCase):
    """The length and the pinned time live on the task, because the day plan reads them."""

    def setUp(self):
        self.user = User.objects.create_user(
            email="fields@example.com", password=PASSWORD, name="حقول"
        )
        self.client.force_login(self.user)

    def post(self, name, payload, **kwargs):
        return self.client.post(
            reverse(name, kwargs=kwargs), data=json.dumps(payload), content_type="application/json"
        )

    def test_a_new_task_is_thirty_minutes_by_default(self):
        task = self.post("board_create", {"title": "حاجة"}).json()["task"]
        self.assertEqual(task["minutes"], 30)
        self.assertEqual(task["fixed"], "")

    def test_a_length_is_kept(self):
        task = self.post("board_create", {"title": "حاجة", "minutes": 45}).json()["task"]
        self.assertEqual(task["minutes"], 45)

    def test_a_length_outside_the_day_is_refused(self):
        for minutes in (0, 4, 481, 1000):
            response = self.post("board_create", {"title": "حاجة", "minutes": minutes})
            self.assertEqual(response.status_code, 400)
            self.assertEqual(response.json()["error"], "bad_minutes")

    def test_a_pinned_time_is_kept(self):
        task = self.post("board_create", {"title": "حصة", "fixed": "14:30"}).json()["task"]
        self.assertEqual(task["fixed"], "14:30")

    def test_a_time_that_is_not_a_time_is_refused(self):
        response = self.post("board_create", {"title": "حصة", "fixed": "2:30 pm"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"], "bad_time")

    def test_the_day_plan_reads_the_same_row(self):
        from board.models import BoardTask

        task = self.post("board_create", {"title": "مشتركة", "minutes": 40}).json()["task"]
        row = BoardTask.objects.get(id=task["id"])
        self.assertEqual(row.minutes, 40)
