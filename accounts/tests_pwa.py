"""The installable app: the worker at the root, the offline page, and the tags."""
from django.test import TestCase
from django.urls import reverse


class ServiceWorkerTests(TestCase):
    def test_it_is_served_from_the_root_with_a_javascript_type(self):
        response = self.client.get("/sw.js")
        self.assertEqual(response.status_code, 200)
        self.assertIn("javascript", response["Content-Type"])
        self.assertEqual(response["Service-Worker-Allowed"], "/")

    def test_it_never_caches_pages(self):
        body = self.client.get("/sw.js").content.decode()
        # Pages and API answers must not be written to the cache.
        self.assertIn("var CACHE_VERSION = 'fmty-static-", body)
        self.assertIn("request.mode === 'navigate'", body)
        self.assertNotIn("cache.put(request, copy);\n          });\n        })\n      );\n    }\n\n  if (isPage)", body)

    def test_it_deletes_older_caches_on_activate(self):
        body = self.client.get("/sw.js").content.decode()
        self.assertIn("caches.delete(key)", body)


class OfflinePageTests(TestCase):
    def test_it_opens_without_an_account(self):
        response = self.client.get(reverse("offline"))
        self.assertEqual(response.status_code, 200)
        body = response.content.decode()
        self.assertIn("مفيش اتصال بالنت", body)
        self.assertIn("No internet connection", body)


class InstallTagsTests(TestCase):
    def test_the_landing_page_offers_the_manifest_and_the_worker(self):
        body = self.client.get("/").content.decode()
        self.assertIn("manifest.webmanifest", body)
        self.assertIn("apple-mobile-web-app-capable", body)
        self.assertIn("pwa/install.js", body)

    def test_the_app_pages_carry_the_tags_too(self):
        for url in ("/login/", "/register/"):
            body = self.client.get(url).content.decode()
            self.assertIn("manifest.webmanifest", body, url)

    def test_the_worker_is_registered_at_the_root(self):
        from pathlib import Path

        from django.conf import settings

        script = (Path(settings.BASE_DIR) / "static" / "pwa" / "install.js").read_text(encoding="utf-8")
        self.assertIn("register('/sw.js', { scope: '/' })", script)
        self.assertNotIn("register('/static/pwa/sw.js'", script)
