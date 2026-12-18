"""Seed the verified resources from ``data/tracks.json``.

The catalogue is what a generated path is allowed to link to. Until now it was filled
only by the ``seed_resources`` management command, so a database that had never had that
command run on it held no resources at all, and the roadmap refused to build anything for
any subject. Seeding at migrate time keeps the catalogue in step with the checked links
in the same commit that ships them.

Running it again is harmless: rows are matched on their URL.
"""
import datetime
import json
from pathlib import Path

from django.db import migrations

DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "tracks.json"
KINDS = {"course", "video", "docs", "book", "practice"}
LANGUAGES = {"ar", "en"}


def seed(apps, schema_editor):
    Resource = apps.get_model("roadmap", "Resource")
    data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    checked_on = datetime.date.fromisoformat(data.get("updated_at", "2026-12-12"))
    for track in data.get("tracks", []):
        for step in sorted(track.get("steps", []), key=lambda item: item.get("order", 0)):
            topics = ",".join(filter(None, [track["id"], step.get("id", ""), step.get("name", "")]))
            for resource in step.get("resources", []):
                Resource.objects.update_or_create(
                    url=resource["url"],
                    defaults={
                        "title": resource.get("title_ar", "")[:200],
                        "site": resource.get("provider", "")[:80],
                        "kind": resource.get("kind") if resource.get("kind") in KINDS else "course",
                        "language": resource.get("lang") if resource.get("lang") in LANGUAGES else "ar",
                        "topics": topics[:300],
                        "verified_at": checked_on,
                        "verified_note": (resource.get("note_ar") or "")[:300],
                        "is_active": True,
                    },
                )


class Migration(migrations.Migration):

    dependencies = [("roadmap", "0001_initial")]

    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
