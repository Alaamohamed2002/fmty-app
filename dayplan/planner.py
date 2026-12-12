"""Laying her tasks inside the free windows she actually has.

No model, no guessing. She says when she is free (one or more windows), and the tasks go
inside those windows only: in her order, never split across a window, and a task that
does not fit anywhere is reported as not fitting instead of being squeezed into a gap
that is not free. A short break goes in after a long stretch of work when there is room
for it.
"""
import re
from dataclasses import dataclass, field

MIN_WINDOW = 15
MAX_WINDOWS = 6
MAX_TASKS = 20
MIN_TASK = 5
MAX_TASK = 480
TITLE_MAX = 80
BREAK_MINUTES = 10
BREAK_AFTER = 90

_HHMM = re.compile(r"^(\d{1,2}):(\d{2})$")


class PlanError(Exception):
    code = "plan_error"
    message = "مش عارفين نعمل الخطة."


class BadWindow(PlanError):
    code = "bad_window"
    message = "لازم تحطي وقت فراغ واحد على الأقل، مدته ١٥ دقيقة أو أكتر."


class NoTasks(PlanError):
    code = "tasks_required"
    message = "اكتبي مهمة واحدة على الأقل."


class TooManyTasks(PlanError):
    code = "too_many_tasks"
    message = f"أقصى عدد مهام {MAX_TASKS}."


class BadTask(PlanError):
    code = "bad_task"
    message = "كل مهمة محتاجة اسم ومدة من ٥ دقايق لـ ٨ ساعات."


class BadTime(PlanError):
    code = "bad_time"
    message = "الوقت لازم يكون بالشكل ده: ٠٧:٣٠."


def minutes_of(value):
    match = _HHMM.match(str(value or "").strip())
    if not match:
        raise BadTime()
    hours, minutes = int(match.group(1)), int(match.group(2))
    if not (0 <= hours <= 23 and 0 <= minutes <= 59):
        raise BadTime()
    return hours * 60 + minutes


def clock(total):
    total = int(total) % (24 * 60)
    return f"{total // 60:02d}:{total % 60:02d}"


@dataclass
class Task:
    title: str
    minutes: int
    fixed: int | None = None
    position: int = 0


@dataclass
class Block:
    kind: str  # task | break
    title: str
    start: int
    end: int
    minutes: int
    task: int = 0

    def as_dict(self):
        return {
            "kind": self.kind,
            "title": self.title,
            "start": clock(self.start),
            "end": clock(self.end),
            "minutes": self.minutes,
            "task": self.task,
        }


@dataclass
class Plan:
    windows: list = field(default_factory=list)  # [(start, end)]
    blocks: list = field(default_factory=list)
    unscheduled: list = field(default_factory=list)

    @property
    def busy_minutes(self):
        # A short break is part of the plan too: it is time inside her window that is
        # already spoken for, so it is not offered back to her as free time.
        return sum(block.minutes for block in self.blocks)

    @property
    def free_minutes(self):
        total = sum(end - start for start, end in self.windows)
        return max(0, total - self.busy_minutes)

    def as_dict(self):
        return {
            "windows": [
                {"start": clock(start), "end": clock(end), "minutes": end - start}
                for start, end in self.windows
            ],
            "blocks": [block.as_dict() for block in self.blocks],
            "unscheduled": self.unscheduled,
            "busy_minutes": self.busy_minutes,
            "free_minutes": self.free_minutes,
        }


def parse_windows(raw_windows):
    if not isinstance(raw_windows, list) or not raw_windows:
        raise BadWindow()
    if len(raw_windows) > MAX_WINDOWS:
        raise BadWindow()
    windows = []
    for raw in raw_windows:
        if not isinstance(raw, dict):
            raise BadWindow()
        start = minutes_of(raw.get("start"))
        end = minutes_of(raw.get("end"))
        if end <= start:
            end += 24 * 60  # a window that runs past midnight
        if end - start < MIN_WINDOW:
            raise BadWindow()
        windows.append((start, end))

    windows.sort()
    merged = [windows[0]]
    for start, end in windows[1:]:
        last_start, last_end = merged[-1]
        if start <= last_end:  # touching or overlapping: one free stretch
            merged[-1] = (last_start, max(last_end, end))
        else:
            merged.append((start, end))
    return merged


def parse_tasks(raw_tasks):
    if not isinstance(raw_tasks, list) or not raw_tasks:
        raise NoTasks()
    if len(raw_tasks) > MAX_TASKS:
        raise TooManyTasks()
    tasks = []
    for index, raw in enumerate(raw_tasks, start=1):
        if not isinstance(raw, dict):
            raise BadTask()
        title = " ".join(str(raw.get("title") or "").split())[:TITLE_MAX]
        try:
            minutes = int(raw.get("minutes"))
        except (TypeError, ValueError):
            raise BadTask() from None
        if not title or not (MIN_TASK <= minutes <= MAX_TASK):
            raise BadTask()
        fixed = minutes_of(raw["fixed"]) if raw.get("fixed") else None
        tasks.append(Task(title=title, minutes=minutes, fixed=fixed, position=index))
    return tasks


def _subtract(windows, blocks):
    """The free stretches left once the fixed blocks are taken out."""
    free = []
    for start, end in windows:
        pieces = [(start, end)]
        for block in sorted(blocks, key=lambda item: item.start):
            next_pieces = []
            for piece_start, piece_end in pieces:
                if block.end <= piece_start or block.start >= piece_end:
                    next_pieces.append((piece_start, piece_end))
                    continue
                if block.start > piece_start:
                    next_pieces.append((piece_start, block.start))
                if block.end < piece_end:
                    next_pieces.append((block.end, piece_end))
            pieces = next_pieces
        free.extend(piece for piece in pieces if piece[1] - piece[0] >= MIN_WINDOW)
    return free


def build_plan(windows, tasks):
    plan = Plan(windows=list(windows))

    fixed = sorted([task for task in tasks if task.fixed is not None], key=lambda task: task.fixed)
    for task in fixed:
        room = next(
            (
                (start, end)
                for start, end in plan.windows
                if task.fixed >= start and task.fixed + task.minutes <= end
            ),
            None,
        )
        if room is None:
            plan.unscheduled.append(
                {
                    "title": task.title,
                    "minutes": task.minutes,
                    "reason": "وقتها الثابت مش جوه وقت فراغ عندك.",
                }
            )
            continue
        plan.blocks.append(
            Block(
                kind="task",
                title=task.title,
                start=task.fixed,
                end=task.fixed + task.minutes,
                minutes=task.minutes,
                task=task.position,
            )
        )

    free = _subtract(plan.windows, plan.blocks)
    moving = [task for task in tasks if task.fixed is None]
    index = 0
    worked = 0
    for task in moving:
        placed = False
        while index < len(free):
            start, end = free[index]
            if task.minutes <= end - start:
                block = Block(
                    kind="task",
                    title=task.title,
                    start=start,
                    end=start + task.minutes,
                    minutes=task.minutes,
                    task=task.position,
                )
                plan.blocks.append(block)
                worked += task.minutes
                cursor = block.end
                if worked >= BREAK_AFTER and cursor + BREAK_MINUTES <= end:
                    plan.blocks.append(
                        Block(
                            kind="break",
                            title="راحة قصيرة",
                            start=cursor,
                            end=cursor + BREAK_MINUTES,
                            minutes=BREAK_MINUTES,
                        )
                    )
                    cursor += BREAK_MINUTES
                    worked = 0
                free[index] = (cursor, end)
                placed = True
                break
            index += 1
        if not placed:
            plan.unscheduled.append({"title": task.title, "minutes": task.minutes})

    plan.blocks.sort(key=lambda block: (block.start, block.kind != "task"))
    return plan
