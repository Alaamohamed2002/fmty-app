"""Resources a human checked, and the roadmaps generated from them.

The rule this file exists to protect: a link a student sees comes from a ``Resource``
row somebody opened and checked, never from a model. ``Roadmap`` stores the steps with a
copy of the resource as it was when the roadmap was built, so a later edit to a resource
does not silently change a page that was already generated.
"""
import hashlib

from django.db import models


class Resource(models.Model):
    class Kind(models.TextChoices):
        COURSE = "course", "كورس"
        VIDEO = "video", "فيديو"
        DOCS = "docs", "مرجع"
        BOOK = "book", "كتاب"
        PRACTICE = "practice", "تمارين"

    class Language(models.TextChoices):
        AR = "ar", "عربي"
        EN = "en", "إنجليزي"

    title = models.CharField("العنوان", max_length=200)
    url = models.URLField("اللينك", max_length=500)
    site = models.CharField("الموقع", max_length=80)
    kind = models.CharField("النوع", max_length=10, choices=Kind.choices, default=Kind.COURSE)
    language = models.CharField("اللغة", max_length=2, choices=Language.choices, default=Language.AR)
    topics = models.CharField(
        "المواضيع",
        max_length=300,
        blank=True,
        help_text="كلمات مفتاحية مفصولة بفاصلة، بتستخدم في ترتيب المصادر قبل التوليد.",
    )
    verified_at = models.DateField("آخر تحقق")
    verified_note = models.CharField("اللي اتأكد منه", max_length=300, blank=True)
    is_active = models.BooleanField("متاح", default=True)

    class Meta:
        ordering = ["-verified_at", "title"]
        indexes = [models.Index(fields=["is_active", "-verified_at"], name="roadmap_res_active_idx")]

    def __str__(self):
        return f"{self.title} ({self.site})"

    @property
    def topic_list(self):
        return [topic.strip() for topic in (self.topics or "").split(",") if topic.strip()]

    def as_catalogue_line(self):
        return " | ".join(
            [
                str(self.pk),
                self.title,
                self.site,
                self.language,
                ", ".join(self.topic_list) or "-",
            ]
        )

    def as_step_copy(self):
        """What a generated roadmap keeps, so the page does not change under it."""
        return {
            "resource_id": self.pk,
            "title": self.title,
            "url": self.url,
            "site": self.site,
            "language": self.language,
            "verified_at": self.verified_at.isoformat(),
        }


def catalogue_version(resources=None):
    """A short fingerprint of the active catalogue; a change means regenerate."""
    rows = resources if resources is not None else Resource.objects.filter(is_active=True)
    parts = [
        f"{resource.pk}:{resource.url}:{resource.verified_at.isoformat()}"
        for resource in sorted(rows, key=lambda item: item.pk)
    ]
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()[:16]


class Roadmap(models.Model):
    cache_key = models.CharField("مفتاح الكاش", max_length=160, unique=True)
    track_label = models.CharField("الموضوع زي ما اتكتب", max_length=120)
    language = models.CharField("اللغة", max_length=2, default="ar")
    steps = models.JSONField("الخطوات", default=list)
    catalogue_version = models.CharField("نسخة الكتالوج", max_length=32)
    model = models.CharField("الموديل", max_length=60, blank=True)
    created_at = models.DateTimeField("اتعملت", auto_now_add=True)
    last_served_at = models.DateTimeField("آخر مرة اتقدمت", null=True, blank=True)
    serve_count = models.PositiveIntegerField("عدد المرات", default=0)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.track_label} ({self.cache_key})"
