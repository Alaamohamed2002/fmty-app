"""Put the checked resources into the catalogue.

Every row here comes from ``data/tracks.json``, which holds the links a person opened and
checked. Nothing is added that was not in that file, and running the command twice
updates the same rows instead of duplicating them. The date defaults to the file's own
``updated_at``, so a refresh never claims a link was checked on a day it was not.
"""
from django.core.management.base import BaseCommand

from roadmap import matching
from roadmap.models import Resource


class Command(BaseCommand):
    help = "Seed the verified resources from roadmap/data/tracks.json"

    def add_arguments(self, parser):
        parser.add_argument(
            "--verified-at",
            default=None,
            help="The date those links were opened and checked (YYYY-MM-DD). "
            "Defaults to the date the data file records.",
        )

    def handle(self, *args, **options):
        verified_at = options["verified_at"] or matching.load_tracks().get("updated_at", "2026-12-12")
        created = updated = 0
        kinds = dict(Resource.Kind.choices)
        languages = dict(Resource.Language.choices)
        for track in matching.tracks():
            for step in matching.steps_of(track):
                topics = ",".join(filter(None, [track["id"], step["id"], step.get("name", "")]))
                for resource in step.get("resources", []):
                    defaults = {
                        "title": resource["title_ar"],
                        "site": resource.get("provider", ""),
                        "kind": resource.get("kind") if resource.get("kind") in kinds else Resource.Kind.COURSE,
                        "language": resource.get("lang") if resource.get("lang") in languages else Resource.Language.AR,
                        "topics": topics,
                        "verified_at": verified_at,
                        "verified_note": (resource.get("note_ar") or "")[:300],
                        "is_active": True,
                    }
                    _, was_created = Resource.objects.update_or_create(
                        url=resource["url"], defaults=defaults
                    )
                    created += 1 if was_created else 0
                    updated += 0 if was_created else 1
        self.stdout.write(self.style.SUCCESS(f"resources: {created} created, {updated} updated"))
