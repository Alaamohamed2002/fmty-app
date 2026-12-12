from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

User = get_user_model()


class LakhliPageTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="alaa@example.com", password="Fmty-2026-strong", name="آلاء"
        )

    def test_the_screen_sends_a_visitor_to_the_login_screen(self):
        response = self.client.get(reverse("lakhli_page"))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], f"{reverse('login')}?next={reverse('lakhli_page')}")

    def test_the_screen_loads_for_its_owner_only(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("lakhli_page"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers.get("X-Robots-Tag"), "noindex")
        self.assertContains(response, 'name="robots" content="noindex"')
        # the interface is wired to the Django adapter, not its demo data
        self.assertContains(response, "FMTY_LAKHASLY_SERVER")
        self.assertContains(response, "lakhli/adapter.js")
        self.assertContains(response, "csrf")
        # and the page says what works and what does not
        self.assertContains(response, "الصور والصور الممسوحة، والسؤال على الملخص")
        self.assertNotContains(response, "مبتتحفظش بعد ما تقفل الصفحة")

    def test_the_screen_is_not_in_the_sitemap(self):
        body = self.client.get("/sitemap.xml").content.decode()
        self.assertNotIn("lakhli", body)
