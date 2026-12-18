import io

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from complaints.models import Complaint, Location


class PublicPagesTests(TestCase):
    def test_project_settings(self):
        self.assertEqual(settings.TIME_ZONE, "Asia/Kathmandu")
        self.assertTrue(settings.SECRET_KEY)
        self.assertNotIn("django-insecure", settings.SECRET_KEY)

    def test_all_public_pages_load(self):
        pages = {
            "core:home": "core/home.html",
            "core:about": "core/about.html",
            "core:how_it_works": "core/how_it_works.html",
            "core:contact": "core/contact.html",
        }
        for name, template in pages.items():
            with self.subTest(page=name):
                response = self.client.get(reverse(name))
                self.assertEqual(response.status_code, 200)
                self.assertTemplateUsed(response, template)
                self.assertTemplateUsed(response, "base.html")
                self.assertContains(response, "/static/css/app.css")
                self.assertContains(response, "/static/js/nav.js")

    def test_navigation_and_footer_links(self):
        response = self.client.get(reverse("core:home"))
        for name in ("core:about", "core:how_it_works", "core:contact", "complaints:public_list"):
            self.assertContains(response, f'href="{reverse(name)}"')
        self.assertContains(response, 'aria-controls="mobile-menu"')

    def test_current_page_is_marked_in_nav(self):
        response = self.client.get(reverse("core:about"))
        self.assertContains(response, f'href="{reverse("core:about")}"')
        self.assertContains(response, 'aria-current="page"')

    def test_home_empty_state(self):
        response = self.client.get(reverse("core:home"))
        self.assertContains(response, "No problems have been reported yet")
        self.assertContains(response, reverse("accounts:register"))  # "Report a problem"

    def test_home_stats_and_recent(self):
        user = get_user_model().objects.create_user("c@example.com", "Strong-pass-123")
        S = Complaint.Status
        for status in (S.SUBMITTED, S.IN_PROGRESS, S.RESOLVED, S.REJECTED):
            c = Complaint.objects.create(
                reporter=user, title=f"Issue {status}", description="d", category="roads", status=status
            )
            Location.objects.create(complaint=c, address="Chaubiskothi")
        response = self.client.get(reverse("core:home"))
        stats = response.context["stats"]
        self.assertEqual(stats, {"total": 3, "active": 1, "resolved": 1})  # rejected not counted
        self.assertNotContains(response, "Issue rejected")
        self.assertEqual(len(response.context["recent"]), 3)

    def test_contact_email_setting(self):
        with self.settings(CONTACT_EMAIL="team@example.com"):
            self.assertContains(self.client.get(reverse("core:contact")), "mailto:team@example.com")
        with self.settings(CONTACT_EMAIL=""):
            self.assertContains(self.client.get(reverse("core:contact")), "has not been published yet")


class SeedDemoTests(TestCase):
    def test_creates_accounts_and_can_run_twice(self):
        import shutil
        import tempfile

        from django.contrib.auth import get_user_model
        from django.core.management import call_command

        media = tempfile.mkdtemp(prefix="nv-test-media-")
        self.addCleanup(shutil.rmtree, media, ignore_errors=True)
        with self.settings(DEBUG=True, MEDIA_ROOT=media):
            call_command("seed_demo", stdout=io.StringIO())
            call_command("seed_demo", stdout=io.StringIO())
        User = get_user_model()
        self.assertEqual(User.objects.filter(email__endswith="@demo.np").count(), 3)
        staff = User.objects.get(email="roads.staff@demo.np")
        self.assertTrue(staff.is_department_staff and staff.department.name == "Roads Department")
        self.assertTrue(self.client.login(email="admin@demo.np", password="Demo@12345"))
        statuses = sorted(Complaint.objects.values_list("status", flat=True))
        self.assertEqual(statuses, sorted(["in_progress", "submitted", "under_review", "assigned", "resolved", "submitted"]))
        self.assertEqual(Complaint.objects.filter(images__isnull=False).distinct().count(), 6)

    def test_refuses_when_debug_off(self):
        from django.core.management import CommandError, call_command

        with self.settings(DEBUG=False), self.assertRaises(CommandError):
            call_command("seed_demo", stdout=io.StringIO())


class LanguageTests(TestCase):
    def test_english_by_default_and_nepali_after_switch(self):
        home = reverse("core:home")
        self.assertContains(self.client.get(home), "Your Community. Your Voice. Our Responsibility.")
        response = self.client.post(reverse("set_language"), {"language": "ne", "next": home})
        self.assertRedirects(response, home)
        page = self.client.get(home)
        self.assertContains(page, '<html lang="ne"')
        self.assertContains(page, "तपाईंको समुदाय। तपाईंको आवाज। हाम्रो जिम्मेवारी।")
        self.assertContains(page, "समस्या रिपोर्ट गर्नुहोस्")

    def test_every_marked_text_is_translated(self):
        from django.core.management import call_command

        out = io.StringIO()
        call_command("translations", "--check", stdout=out)
        self.assertIn(" 0 missing.", out.getvalue())
