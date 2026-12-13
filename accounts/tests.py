"""Behaviour tests for the real account flow (registration, login, logout)."""
from django.conf import settings
from django.contrib.auth import SESSION_KEY, get_user_model
from django.test import TestCase

from .tests_base import CacheClearingTestCase
from django.urls import reverse

User = get_user_model()

PASSWORD = "Fmty-2026-strong"


class RegisterTests(CacheClearingTestCase):
    def setUp(self):
        super().setUp()
        self.url = reverse("register")

    def post(self, **overrides):
        data = {
            "role": "teacher",
            "name": "آلاء محمد",
            "email": "alaa@example.com",
            "password": PASSWORD,
        }
        data.update(overrides)
        return self.client.post(self.url, data)

    def test_page_renders_register_face(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'data-mode="register"')
        self.assertContains(response, 'name="password"')
        self.assertContains(response, 'name="role"')

    def test_register_creates_user_in_database_and_signs_in(self):
        response = self.post()
        self.assertRedirects(response, reverse("home"), fetch_redirect_response=False)
        user = User.objects.get(email="alaa@example.com")
        self.assertEqual(user.name, "آلاء محمد")
        self.assertEqual(user.role, User.Role.TEACHER)
        self.assertTrue(user.check_password(PASSWORD))
        self.assertNotEqual(user.password, PASSWORD)  # stored hashed
        self.assertIn(SESSION_KEY, self.client.session)

    def test_landing_shows_signed_in_state_after_register(self):
        self.post()
        response = self.client.get(reverse("home"))
        self.assertContains(response, "آلاء محمد")
        self.assertContains(response, "خروج")
        self.assertNotContains(response, "ابدأ مجانًا</a>")

    def test_duplicate_email_is_rejected_case_insensitively(self):
        self.post()
        self.client.post(reverse("logout"))
        response = self.post(email="ALAA@Example.com")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(User.objects.count(), 1)
        self.assertContains(response, "الإيميل ده مستخدم قبل كده")
        self.assertContains(response, 'class="field err"', count=1)

    def test_short_password_is_rejected(self):
        response = self.post(password="short7")
        self.assertEqual(User.objects.count(), 0)
        self.assertContains(response, "٨ حروف على الأقل")

    def test_common_password_is_rejected(self):
        response = self.post(password="password")
        self.assertEqual(User.objects.count(), 0)
        self.assertContains(response, "الباسورد ده سهل تتوقعه")

    def test_missing_name_is_rejected(self):
        response = self.post(name="  ")
        self.assertEqual(User.objects.count(), 0)
        self.assertContains(response, "اكتب اسمك")

    def test_invalid_email_is_rejected(self):
        response = self.post(email="not-an-email")
        self.assertEqual(User.objects.count(), 0)
        self.assertContains(response, "الإيميل ده مش مظبوط")

    def test_form_keeps_name_and_email_after_an_error(self):
        response = self.post(password="short7", email="alaa2@example.com")
        self.assertContains(response, 'value="alaa2@example.com"')
        self.assertContains(response, 'value="آلاء محمد"')

    def test_email_is_stored_lower_case(self):
        self.post(email="Alaa.Mohamed@Example.COM")
        self.assertTrue(User.objects.filter(email="alaa.mohamed@example.com").exists())

    def test_register_requires_csrf_token(self):
        client = self.client_class(enforce_csrf_checks=True)
        response = client.post(self.url, {"role": "student", "name": "ا", "email": "a@b.co", "password": PASSWORD})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(User.objects.count(), 0)


class LoginTests(CacheClearingTestCase):
    def setUp(self):
        super().setUp()
        self.user = User.objects.create_user(email="alaa@example.com", password=PASSWORD, name="آلاء", role="student")
        self.url = reverse("login")

    def test_page_renders_login_face(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'data-mode="login"')

    def test_login_with_correct_password(self):
        response = self.client.post(self.url, {"email": "alaa@example.com", "password": PASSWORD})
        self.assertRedirects(response, reverse("home"), fetch_redirect_response=False)
        self.assertEqual(int(self.client.session[SESSION_KEY]), self.user.pk)

    def test_login_email_is_case_insensitive(self):
        response = self.client.post(self.url, {"email": "ALAA@Example.com", "password": PASSWORD})
        self.assertRedirects(response, reverse("home"), fetch_redirect_response=False)

    def test_login_with_wrong_password(self):
        response = self.client.post(self.url, {"email": "alaa@example.com", "password": "wrong-password-1"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "الإيميل أو الباسورد مش مظبوط")
        self.assertNotIn(SESSION_KEY, self.client.session)

    def test_login_with_unknown_email_gives_the_same_message(self):
        response = self.client.post(self.url, {"email": "nobody@example.com", "password": PASSWORD})
        self.assertContains(response, "الإيميل أو الباسورد مش مظبوط")

    def test_login_keeps_email_after_error(self):
        response = self.client.post(self.url, {"email": "alaa@example.com", "password": "wrong-password-1"})
        self.assertContains(response, 'value="alaa@example.com"')

    def test_next_redirect_is_honoured(self):
        response = self.client.post(self.url, {"email": "alaa@example.com", "password": PASSWORD, "next": "/login/"})
        self.assertRedirects(response, "/login/", fetch_redirect_response=False)

    def test_external_next_is_ignored(self):
        response = self.client.post(
            self.url, {"email": "alaa@example.com", "password": PASSWORD, "next": "https://evil.example/"}
        )
        self.assertRedirects(response, reverse("home"), fetch_redirect_response=False)

    def test_signed_in_user_visiting_login_goes_home(self):
        self.client.force_login(self.user)
        response = self.client.get(self.url)
        self.assertRedirects(response, reverse("home"), fetch_redirect_response=False)


class LogoutTests(CacheClearingTestCase):
    def setUp(self):
        super().setUp()
        self.user = User.objects.create_user(email="alaa@example.com", password=PASSWORD, name="آلاء")

    def test_logout_ends_the_session(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse("logout"))
        self.assertRedirects(response, reverse("home"), fetch_redirect_response=False)
        self.assertNotIn(SESSION_KEY, self.client.session)

    def test_logout_requires_post(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("logout"))
        self.assertEqual(response.status_code, 405)
        self.assertIn(SESSION_KEY, self.client.session)


class PageTests(CacheClearingTestCase):
    def test_landing_is_public_and_indexable(self):
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("noindex", response.headers.get("X-Robots-Tag", ""))
        self.assertContains(response, 'name="description"')
        self.assertContains(response, 'rel="canonical"')
        self.assertContains(response, "حضّر وذاكر")

    def test_landing_shows_signed_out_actions(self):
        response = self.client.get(reverse("home"))
        self.assertContains(response, "تسجيل")
        self.assertContains(response, reverse("login"))

    def test_auth_pages_are_noindex(self):
        for name in ("login", "register"):
            response = self.client.get(reverse(name))
            self.assertEqual(response.headers.get("X-Robots-Tag"), "noindex")
            self.assertContains(response, 'name="robots" content="noindex"')

    def test_robots_and_sitemap(self):
        robots = self.client.get("/robots.txt")
        self.assertEqual(robots.status_code, 200)
        self.assertEqual(robots["Content-Type"], "text/plain; charset=utf-8")
        self.assertContains(robots, "Sitemap: http://127.0.0.1:8000/sitemap.xml")

        sitemap = self.client.get("/sitemap.xml")
        self.assertEqual(sitemap.status_code, 200)
        self.assertEqual(sitemap["Content-Type"], "application/xml; charset=utf-8")
        body = sitemap.content.decode()
        self.assertIn("<loc>http://127.0.0.1:8000/</loc>", body)
        self.assertNotIn("login", body)
        self.assertNotIn("register", body)

    def test_favicon_and_apple_icon_are_referenced_and_exist(self):
        response = self.client.get(reverse("home"))
        self.assertContains(response, "favicon-32.png")
        self.assertContains(response, "apple-touch-icon.png")
        self.assertTrue((settings.BASE_DIR / "static" / "favicon-32.png").is_file())
        self.assertTrue((settings.BASE_DIR / "static" / "apple-touch-icon.png").is_file())

    def test_home_renders_site_url_from_settings(self):
        response = self.client.get(reverse("home"))
        body = response.content.decode()
        self.assertIn(f'<link rel="canonical" href="{settings.SITE_URL}/">', body)
        # the static URL carries a version stamp after a "?", so match up to it
        self.assertIn(f'content="{settings.SITE_URL}/static/assets/og-cover.jpg', body)
        self.assertNotIn("//static", body)  # no double slash in absolute asset URLs
        self.assertNotIn("github.io", body)
