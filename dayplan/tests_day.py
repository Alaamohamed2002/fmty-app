"""خطة اليوم: tasks go inside the free windows, and nothing is invented to fill a gap."""
import json

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from board.models import BoardTask

from . import planner

User = get_user_model()
PASSWORD = "Fmty-2026-strong"


def at(hhmm):
    return planner.minutes_of(hhmm)


class PlannerTests(TestCase):
    def test_tasks_fill_the_first_window_then_move_to_the_next(self):
        plan = planner.build_plan(
            [(at("07:00"), at("09:00")), (at("21:00"), at("23:00"))],
            [planner.Task("درس", 90, position=1), planner.Task("مراجعة", 60, position=2)],
        )
        blocks = [block for block in plan.blocks if block.kind == "task"]
        self.assertEqual(blocks[0].start, at("07:00"))
        self.assertEqual(blocks[0].end, at("08:30"))
        self.assertEqual(plan.blocks[1].kind, "break")
        self.assertEqual(blocks[1].start, at("21:00"))

    def test_a_task_is_never_split_across_a_gap(self):
        plan = planner.build_plan(
            [(at("07:00"), at("08:00")), (at("20:00"), at("22:00"))],
            [planner.Task("طويل", 90, position=1)],
        )
        blocks = [block for block in plan.blocks if block.kind == "task"]
        self.assertEqual(len(blocks), 1)
        self.assertEqual(blocks[0].start, at("20:00"))
        self.assertEqual(blocks[0].minutes, 90)

    def test_a_task_that_fits_nowhere_is_reported_not_squeezed(self):
        plan = planner.build_plan(
            [(at("07:00"), at("08:00"))],
            [planner.Task("قصير", 30, position=1), planner.Task("طويل", 120, position=2)],
        )
        self.assertEqual([item["title"] for item in plan.unscheduled], ["طويل"])
        self.assertEqual(plan.busy_minutes, 30)

    def test_the_free_minutes_are_counted_from_the_windows_only(self):
        plan = planner.build_plan(
            [(at("07:00"), at("09:00")), (at("21:00"), at("22:00"))],
            [planner.Task("درس", 60, position=1)],
        )
        self.assertEqual(plan.busy_minutes, 60)
        self.assertEqual(plan.free_minutes, 120)

    def test_a_fixed_time_task_keeps_its_time_and_the_rest_flows_around_it(self):
        plan = planner.build_plan(
            [(at("09:00"), at("12:00"))],
            [
                planner.Task("حصة", 60, fixed=at("10:00"), position=1),
                planner.Task("تصحيح", 60, position=2),
            ],
        )
        fixed = [block for block in plan.blocks if block.kind == "task" and block.start == at("10:00")]
        self.assertEqual(len(fixed), 1)
        others = [block for block in plan.blocks if block.kind == "task" and block.start != at("10:00")]
        self.assertEqual(len(others), 1)
        self.assertEqual(others[0].start, at("09:00"))

    def test_a_fixed_task_outside_every_window_is_reported(self):
        plan = planner.build_plan(
            [(at("19:00"), at("21:00"))],
            [planner.Task("حصة", 60, fixed=at("10:00"), position=1)],
        )
        self.assertEqual(plan.blocks, [])
        self.assertEqual(len(plan.unscheduled), 1)

    def test_overlapping_windows_become_one_stretch(self):
        windows = planner.parse_windows(
            [{"start": "07:00", "end": "09:00"}, {"start": "08:30", "end": "10:00"}]
        )
        self.assertEqual(windows, [(at("07:00"), at("10:00"))])

    def test_a_window_shorter_than_fifteen_minutes_is_refused(self):
        with self.assertRaises(planner.BadWindow):
            planner.parse_windows([{"start": "07:00", "end": "07:10"}])

    def test_a_bad_time_is_refused(self):
        with self.assertRaises(planner.BadTime):
            planner.parse_windows([{"start": "25:00", "end": "26:00"}])

    def test_a_task_needs_a_name_and_a_sane_length(self):
        with self.assertRaises(planner.BadTask):
            planner.parse_tasks([{"title": "  ", "minutes": 30}])
        with self.assertRaises(planner.BadTask):
            planner.parse_tasks([{"title": "درس", "minutes": 3}])
        with self.assertRaises(planner.BadTask):
            planner.parse_tasks([{"title": "درس", "minutes": 600}])

    def test_no_tasks_at_all_is_refused(self):
        with self.assertRaises(planner.NoTasks):
            planner.parse_tasks([])

    def test_a_window_that_runs_past_midnight_works(self):
        windows = planner.parse_windows([{"start": "22:00", "end": "01:00"}])
        self.assertEqual(windows, [(at("22:00"), at("22:00") + 180)])


class EndpointTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="day@example.com", password=PASSWORD)
        self.client.force_login(self.user)

    def post(self, **body):
        return self.client.post(
            reverse("day_plan"), data=json.dumps(body), content_type="application/json"
        )

    def test_a_plan_comes_back_with_blocks_inside_the_windows(self):
        BoardTask.objects.create(owner=self.user, title="تحضير", minutes=60)
        BoardTask.objects.create(owner=self.user, title="تصحيح", minutes=45)
        response = self.post(windows=[{"start": "07:00", "end": "09:00"}])
        self.assertEqual(response.status_code, 200)
        plan = response.json()["plan"]
        self.assertEqual(len([b for b in plan["blocks"] if b["kind"] == "task"]), 2)
        for block in plan["blocks"]:
            self.assertGreaterEqual(block["start"], "07:00")
            self.assertLessEqual(block["end"], "09:00")

    def test_a_plan_without_windows_is_refused(self):
        BoardTask.objects.create(owner=self.user, title="تحضير", minutes=60)
        response = self.post(windows=[])
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"], "bad_window")

    def test_signing_out_is_refused(self):
        self.client.logout()
        response = self.post(windows=[{"start": "07:00", "end": "09:00"}])
        self.assertEqual(response.status_code, 302)

    def test_the_page_opens_for_a_signed_in_teacher(self):
        response = self.client.get(reverse("day_page"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "dayplan/day.js")

    def test_the_landing_card_points_at_the_day_page_and_says_nothing_about_soon(self):
        html = self.client.get(reverse("home")).content.decode()
        self.assertIn(f'href="{reverse("day_page")}"', html)
        self.assertNotIn('<h3>خطة اليوم</h3><span class="soon">', html)



class DayPlanAccountTests(TestCase):
    """Her day lives on her account, and its tasks are the board's tasks."""

    def setUp(self):
        self.user = User.objects.create_user(
            email="day@example.com", password=PASSWORD, name="يوم"
        )
        self.client.force_login(self.user)

    def post(self, name, payload):
        return self.client.post(
            reverse(name), data=json.dumps(payload), content_type="application/json"
        )

    def task(self, title, minutes=30, fixed="", done=False, owner=None):
        return BoardTask.objects.create(
            owner=owner or self.user, title=title, minutes=minutes, fixed=fixed, done=done
        )

    def test_state_needs_a_signed_in_account(self):
        self.client.logout()
        response = self.client.get(reverse("day_state"))
        self.assertIn(response.status_code, (302, 403))

    def test_state_lists_her_open_tasks_and_leaves_out_done_ones(self):
        self.task("تحضير درس", minutes=60)
        self.task("خلصت خلاص", minutes=20, done=True)
        body = self.client.get(reverse("day_state")).json()["day"]
        self.assertEqual([task["title"] for task in body["tasks"]], ["تحضير درس"])
        self.assertEqual(body["tasks"][0]["minutes"], 60)

    def test_saving_the_windows_then_reading_them_back(self):
        payload = {"windows": [{"start": "07:00", "end": "08:15"}, {"start": "21:00", "end": "23:00"}]}
        self.assertEqual(self.post("day_save", payload).status_code, 200)
        body = self.client.get(reverse("day_state")).json()["day"]
        self.assertEqual([w["start"] for w in body["windows"]], ["07:00", "21:00"])

    def test_a_window_that_makes_no_sense_is_not_stored(self):
        response = self.post("day_save", {"windows": []})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"], "bad_window")

    def test_the_plan_uses_her_saved_tasks(self):
        self.task("تحضير درس", minutes=60)
        self.task("تصحيح واجب", minutes=45)
        response = self.post("day_plan", {"windows": [{"start": "07:00", "end": "09:00"}]})
        self.assertEqual(response.status_code, 200)
        blocks = response.json()["plan"]["blocks"]
        self.assertEqual([block["title"] for block in blocks if block["kind"] == "task"], ["تحضير درس", "تصحيح واجب"])
        self.assertTrue(all(block.get("task_id") for block in blocks if block["kind"] == "task"))

    def test_a_pinned_task_keeps_its_time_in_the_plan(self):
        self.task("حصة أونلاين", minutes=60, fixed="14:30")
        response = self.post(
            "day_plan", {"windows": [{"start": "14:00", "end": "16:00"}, {"start": "21:00", "end": "22:00"}]}
        )
        blocks = [b for b in response.json()["plan"]["blocks"] if b["kind"] == "task"]
        self.assertEqual(blocks[0]["start"], "14:30")

    def test_the_plan_says_so_when_there_are_no_tasks(self):
        response = self.post("day_plan", {"windows": [{"start": "07:00", "end": "09:00"}]})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"], "tasks_required")

    def test_a_task_marked_done_on_the_board_leaves_the_plan(self):
        task = self.task("تصحيح واجب", minutes=45)
        windows = {"windows": [{"start": "07:00", "end": "09:00"}]}
        self.assertEqual(len(self.post("day_plan", windows).json()["plan"]["blocks"]), 1)
        self.client.post(
            reverse("board_update", kwargs={"task_id": task.id}),
            data=json.dumps({"done": True}),
            content_type="application/json",
        )
        response = self.post("day_plan", windows)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"], "tasks_required")

    def test_a_task_written_on_the_board_shows_up_here(self):
        self.client.post(
            reverse("board_create"),
            data=json.dumps({"title": "من البورد", "priority": "high", "minutes": 25}),
            content_type="application/json",
        )
        body = self.client.get(reverse("day_state")).json()["day"]
        self.assertEqual([task["title"] for task in body["tasks"]], ["من البورد"])
        self.assertEqual(body["tasks"][0]["minutes"], 25)

    def test_another_account_has_its_own_day_and_its_own_tasks(self):
        self.task("بتاعتي", minutes=30)
        self.post("day_save", {"windows": [{"start": "07:00", "end": "09:00"}]})
        other = User.objects.create_user(email="other-day@example.com", password=PASSWORD, name="تاني")
        self.client.force_login(other)
        body = self.client.get(reverse("day_state")).json()["day"]
        self.assertEqual(body["tasks"], [])
        self.assertEqual(body["windows"], [])
