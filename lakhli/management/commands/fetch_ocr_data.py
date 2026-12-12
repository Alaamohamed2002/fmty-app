"""Download tesseract's Arabic and English language data into the project.

The files come from the official tesseract-ocr tessdata_fast repository and are kept in
`tessdata/` inside the project (git-ignored), so no system package is needed and no
service is involved at request time.
"""
import hashlib
import urllib.request
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

BASE = "https://github.com/tesseract-ocr/tessdata_fast/raw/main/{name}.traineddata"


class Command(BaseCommand):
    help = "ينزّل ملفات لغة tesseract (عربي وإنجليزي) لمجلد المشروع."

    def add_arguments(self, parser):
        parser.add_argument("--force", action="store_true")

    def handle(self, *args, **options):
        target = Path(getattr(settings, "FMTY_TESSDATA_DIR", settings.BASE_DIR / "tessdata"))
        target.mkdir(parents=True, exist_ok=True)
        for name in ("ara", "eng"):
            path = target / f"{name}.traineddata"
            if path.is_file() and not options["force"]:
                self.stdout.write(f"{name}: موجود بالفعل ({path.stat().st_size} بايت)")
                continue
            url = BASE.format(name=name)
            try:
                with urllib.request.urlopen(url, timeout=60) as response:
                    data = response.read()
            except Exception as exc:  # network, DNS, 404
                raise CommandError(f"مش قادرين ننزّل {name}: {exc}")
            if len(data) < 100_000:
                raise CommandError(f"الملف اللي وصل لـ{name} صغير أوي، مش ملف لغة سليم.")
            path.write_bytes(data)
            digest = hashlib.sha256(data).hexdigest()[:16]
            self.stdout.write(self.style.SUCCESS(f"{name}: {len(data)} بايت (sha256 يبدأ بـ{digest})"))
        self.stdout.write(self.style.SUCCESS(f"ملفات اللغة في {target}"))
