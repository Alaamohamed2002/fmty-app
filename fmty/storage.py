"""Static files that carry their own version.

A phone can hold on to an old CSS or JS file long after a deploy, and a service
worker makes that worse: it serves the copy it cached the first time. The fix here is
to put a stamp in the URL itself, built from the file's size and modification time, so
a changed file gets a new URL and a stale copy can never be shown under the same name.

The file keeps its plain name on disk, which the PWA manifest and the worker's
precache list rely on.
"""
import os

from whitenoise.storage import CompressedStaticFilesStorage


class VersionedCompressedStaticFilesStorage(CompressedStaticFilesStorage):
    """Compressed static files, with ?v=<size and mtime> on every URL."""

    def url(self, name, force=False):
        try:
            base = super().url(name, force=force)
        except TypeError:
            # plain FileSystemStorage.url has no force argument
            base = super().url(name)
        stamp = self.stamp(name)
        if not stamp:
            return base
        separator = "&" if "?" in base else "?"
        return f"{base}{separator}v={stamp}"

    def stamp(self, name):
        """Read from disk every time: a deploy must show up without a restart."""
        try:
            stat = os.stat(self.path(name))
        except OSError:
            return ""
        return f"{stat.st_size:x}{int(stat.st_mtime):x}"
