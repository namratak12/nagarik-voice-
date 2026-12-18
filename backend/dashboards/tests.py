from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from complaints import workflow
from complaints.models import Complaint
from departments.models import Department, Municipality

User = get_user_model()
PASSWORD = "Strong-pass-123"


class DashboardRoutingTests(TestCase):
    def test_login_required(self):
        url = reverse("dashboards:home")
        self.assertRedirects(self.client.get(url), f"{reverse('accounts:login')}?next={url}")

    def test_each_role_goes_to_its_page(self):
        cases = {
            User.Role.CITIZEN: reverse("dashboards:citizen"),
            User.Role.ADMIN: reverse("dashboards:admin"),
            User.Role.STAFF: reverse("work:list"),
        }
        for role, target in cases.items():
            with self.subTest(role=role):
                user = User.objects.create_user(f"{role}@example.com", PASSWORD, role=role)
                self.client.force_login(user)
                self.assertRedirects(self.client.get(reverse("dashboards:home")), target)


class CitizenDashboardTests(TestCase):
    url = reverse("dashboards:citizen")

    def setUp(self):
        self.citizen = User.objects.create_user("c@example.com", PASSWORD, first_name="Sita")
        self.other = User.objects.create_user("o@example.com", PASSWORD)

    def test_only_citizens(self):
        staff = User.objects.create_user("s@example.com", PASSWORD, role=User.Role.STAFF)
        self.client.force_login(staff)
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_empty_state(self):
        self.client.force_login(self.citizen)
        response = self.client.get(self.url)
        self.assertContains(response, "Namaste, Sita")
        self.assertContains(response, "You have not reported any problems yet")

    def test_counts_only_own_complaints(self):
        S = Complaint.Status
        for status in (S.SUBMITTED, S.IN_PROGRESS, S.RESOLVED, S.REJECTED):
            Complaint.objects.create(reporter=self.citizen, title=f"Mine {status}", description="d", category="roads", status=status)
        Complaint.objects.create(reporter=self.other, title="Not mine", description="d", category="roads")
        self.client.force_login(self.citizen)
        response = self.client.get(self.url)
        self.assertEqual(response.context["stats"], {"total": 4, "open": 2, "resolved": 1, "rejected": 1})
        self.assertNotContains(response, "Not mine")
        self.assertContains(response, "Mine submitted")


class AdminDashboardTests(TestCase):
    url = reverse("dashboards:admin")

    def test_only_admins(self):
        for role in (User.Role.CITIZEN, User.Role.STAFF):
            self.client.force_login(User.objects.create_user(f"{role}@example.com", PASSWORD, role=role))
            self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_overview_numbers(self):
        admin = User.objects.create_user("a@example.com", PASSWORD, role=User.Role.ADMIN)
        citizen = User.objects.create_user("c@example.com", PASSWORD)
        dept = Department.objects.create(municipality=Municipality.objects.get(), name="Roads")
        new = Complaint.objects.create(reporter=citizen, title="New one", description="d", category="roads")
        reviewed = Complaint.objects.create(reporter=citizen, title="Reviewed", description="d", category="roads", priority="high")
        workflow.change_status(reviewed, Complaint.Status.UNDER_REVIEW, admin)
        assigned = Complaint.objects.create(reporter=citizen, title="Assigned", description="d", category="roads")
        workflow.assign(assigned, dept, None, admin)

        self.client.force_login(admin)
        response = self.client.get(self.url)
        ctx = response.context
        self.assertEqual(ctx["total"], 3)
        self.assertEqual(ctx["needs_review"], 1)
        self.assertEqual(ctx["unassigned"], 1)
        self.assertEqual(ctx["high_priority"], 1)
        self.assertEqual([d.open_count for d in ctx["departments"]], [1])
        self.assertEqual(list(ctx["latest"]), [new])
        self.assertContains(response, "New one")


class AnalyticsTests(TestCase):
    url = reverse("dashboards:analytics")

    def test_admin_only(self):
        self.client.force_login(User.objects.create_user("c@example.com", PASSWORD))
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_numbers(self):
        import shutil
        import tempfile

        from django.test import override_settings

        from complaints.models import Feedback
        from complaints.tests import make_image

        admin = User.objects.create_user("a@example.com", PASSWORD, role=User.Role.ADMIN)
        citizen = User.objects.create_user("c@example.com", PASSWORD)
        dept = Department.objects.create(municipality=Municipality.objects.get(), name="Roads")
        staff = User.objects.create_user("s@example.com", PASSWORD, role=User.Role.STAFF, department=dept)
        done = Complaint.objects.create(reporter=citizen, title="Done", description="d", category="roads")
        Complaint.objects.create(reporter=citizen, title="Open", description="d", category="water")
        media = tempfile.mkdtemp()
        with override_settings(MEDIA_ROOT=media):
            workflow.assign(done, dept, staff, admin)
            workflow.resolve(done, staff, "Fixed", [make_image()])
        shutil.rmtree(media, ignore_errors=True)
        Feedback.objects.create(complaint=done, citizen=citizen, is_resolved=True, rating=4)

        self.client.force_login(admin)
        response = self.client.get(self.url)
        ctx = response.context
        self.assertEqual(ctx["total"], 2)
        self.assertEqual(ctx["resolution_rate"], 50)
        self.assertEqual(ctx["avg_days"], 0.0)
        self.assertEqual(ctx["avg_rating"], 4)
        self.assertEqual(len(ctx["monthly"]), 12)
        self.assertEqual(ctx["monthly"][-1]["count"], 2)
        self.assertEqual({r["label"]: r["count"] for r in ctx["by_category"]}["Water supply"], 1)
        self.assertEqual(ctx["departments"][0]["resolved"], 1)
        self.assertContains(response, "vendor/chartjs/chart.umd.min.js")
