"""An exam belongs to one account.

The lesson text itself is never stored: it is read once, turned into questions on
the request, and dropped. What stays is the exam the teacher reviewed, so a wrong
answer can be fixed and the two PDFs can be produced again later.
"""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class Difficulty(models.TextChoices):
    EASY = "easy", "سهل"
    MEDIUM = "medium", "متوسط"
    HARD = "hard", "صعب"


class QuestionKind(models.TextChoices):
    MCQ = "mcq", "اختيار من متعدد"
    TF = "tf", "صح أو غلط"
    FILL = "fill", "أكمل الفراغ"


class Exam(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "مراجعة"
        APPROVED = "approved", "معتمد"

    class SourceKind(models.TextChoices):
        SUMMARY = "summary", "من ملخص محفوظ"
        TEXT = "text", "نص الدرس"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="exams",
        verbose_name="صاحب الامتحان",
    )
    title = models.CharField("العنوان", max_length=160)
    source_kind = models.CharField(
        "مصدر الدرس", max_length=10, choices=SourceKind.choices, default=SourceKind.TEXT
    )
    summary = models.ForeignKey(
        "lakhli.SavedSummary",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="exams",
        verbose_name="الملخص",
    )
    types = models.JSONField("أنواع الأسئلة", default=list)
    question_count = models.PositiveSmallIntegerField("عدد الأسئلة", default=10)
    difficulty = models.CharField(
        "المستوى", max_length=10, choices=Difficulty.choices, default=Difficulty.MEDIUM
    )
    status = models.CharField("الحالة", max_length=10, choices=Status.choices, default=Status.DRAFT)
    language = models.CharField("لغة الامتحان", max_length=2, default="ar")
    engine = models.CharField("المحرك", max_length=40, default="local-rules-1")
    engine_note = models.CharField(
        "مين عمل الأسئلة",
        max_length=10,
        default="rules",
        help_text="model: الموديل كتبها، rules: القواعد المحلية كتبتها.",
    )
    created_at = models.DateTimeField("اتعمل", auto_now_add=True)
    approved_at = models.DateTimeField("اتعتمد", null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["owner", "-created_at"], name="exams_exam_owner_idx")]

    def clean(self):
        super().clean()
        if self.summary_id and self.owner_id and self.summary.owner_id != self.owner_id:
            raise ValidationError("الامتحان والملخص لازم يكونوا لنفس الحساب.")

    def __str__(self):
        return f"{self.title} (#{self.pk})"


class Question(models.Model):
    exam = models.ForeignKey(
        Exam, on_delete=models.CASCADE, related_name="questions", verbose_name="الامتحان"
    )
    position = models.PositiveSmallIntegerField("الترتيب")
    kind = models.CharField("النوع", max_length=6, choices=QuestionKind.choices)
    prompt = models.TextField("نص السؤال")
    options = models.JSONField("الاختيارات", default=list, blank=True)
    answer = models.TextField("الإجابة الصح")
    edited = models.BooleanField("اتعدل بإيد المدرس", default=False)

    class Meta:
        ordering = ["position", "id"]
        indexes = [models.Index(fields=["exam", "position"], name="exams_q_exam_idx")]

    def clean(self):
        super().clean()
        if self.kind == QuestionKind.MCQ:
            if len(self.options) != 4:
                raise ValidationError("سؤال الاختيار من متعدد لازم يكون فيه ٤ اختيارات.")
            if self.answer not in self.options:
                raise ValidationError("الإجابة الصح لازم تكون واحدة من الاختيارات.")

    def __str__(self):
        return f"{self.position}. {self.prompt[:40]}"
