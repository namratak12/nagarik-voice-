"""Phase 9: one complaint's full life, driven through real page requests by every role."""

import shutil
import tempfile

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse

from departments.models import Department, Municipality

from .models import Complaint
from .tests import make_image

User = get_user_model()
PASSWORD = "Strong-pass-123"
S = Complaint.Status
MEDIA = tempfile.mkdtemp(prefix="nv-test-media-")


@override_settings(MEDIA_ROOT=MEDIA)
class LifecycleTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(MEDIA, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        self.admin = User.objects.create_user("a@example.com", PASSWORD, role=User.Role.ADMIN)
        self.dept = Department.objects.create(municipality=Municipality.objects.get(), name="Roads")
        self.staff = User.objects.create_user("s@example.com", PASSWORD, role=User.Role.STAFF, department=self.dept)

    def login(self, email):
        self.client.logout()
        self.assertTrue(self.client.login(email=email, password=PASSWORD))

    def status(self):
        return Complaint.objects.get().status

    def test_submit_review_assign_work_resolve_reopen_resolve_confirm(self):
        # Citizen registers and submits a complaint with a photo and a map location.
        response = self.client.post(reverse("accounts:register"), {
            "first_name": "Sita", "last_name": "Sharma", "email": "sita@example.com", "phone": "9812345678",
            "password1": PASSWORD, "password2": PASSWORD,
        })
        self.assertRedirects(response, reverse("dashboards:citizen"))
        citizen = User.objects.get(email="sita@example.com")
        self.client.post(reverse("complaints:submit"), {
            "title": "Deep pothole", "category": "roads", "description": "Large pothole.",
            "photos": [make_image()], "address": "Narayangadh Chowk", "ward_number": "4",
            "latitude": "27.676600", "longitude": "84.434600",
        })
        ref = Complaint.objects.get().reference_number
        self.assertEqual(self.status(), S.SUBMITTED)
        self.assertContains(self.client.get(reverse("complaints:public_list")), ref)

        # Administrator reviews, then assigns to the Roads department and a staff member.
        self.login("a@example.com")
        manage = lambda name, data: self.client.post(reverse("manage:action", args=[ref, name]), data)
        manage("status", {"new_status": "under_review", "remarks": ""})
        self.assertEqual(self.status(), S.UNDER_REVIEW)
        manage("assign", {"department": self.dept.pk, "staff": self.staff.pk, "remarks": ""})
        self.assertEqual(self.status(), S.ASSIGNED)

        # Staff starts work, posts progress, and resolves with an after-repair photo.
        self.login("s@example.com")
        work = lambda name, data=None: self.client.post(reverse("work:action", args=[ref, name]), data or {})
        work("start")
        self.assertEqual(self.status(), S.IN_PROGRESS)
        work("progress", {"note": "Materials ordered.", "photos": [make_image()]})
        work("resolve", {"remarks": "Pothole filled.", "photos": [make_image("after.jpg")]})
        self.assertEqual(self.status(), S.RESOLVED)

        # Citizen says it is not fixed: the complaint reopens and the staff can work on it again.
        self.login("sita@example.com")
        feedback = reverse("complaints:feedback", args=[ref])
        self.client.post(feedback, {"is_resolved": "no", "rating": "2", "comment": "Still there"})
        self.assertEqual(self.status(), S.REOPENED)

        # Reopened work goes back to the administrator, who assigns it again.
        self.login("a@example.com")
        manage("assign", {"department": self.dept.pk, "staff": self.staff.pk, "remarks": "Please redo"})
        self.assertEqual(self.status(), S.ASSIGNED)

        self.login("s@example.com")
        work("start")
        work("resolve", {"remarks": "Resurfaced properly.", "photos": [make_image("after2.jpg")]})
        self.assertEqual(self.status(), S.RESOLVED)

        # Citizen confirms the fix; the complaint stays resolved and the full history is recorded.
        self.login("sita@example.com")
        self.client.post(feedback, {"is_resolved": "yes", "rating": "5", "comment": "Thanks"})
        complaint = Complaint.objects.get()
        self.assertEqual(complaint.status, S.RESOLVED)
        self.assertEqual(
            list(complaint.history.values_list("new_status", flat=True)),
            [S.SUBMITTED, S.UNDER_REVIEW, S.ASSIGNED, S.IN_PROGRESS, S.RESOLVED,
             S.REOPENED, S.ASSIGNED, S.IN_PROGRESS, S.RESOLVED],
        )
        page = self.client.get(reverse("complaints:my_detail", args=[ref]))
        self.assertContains(page, "Resurfaced properly.")
        self.assertTrue(citizen.notifications.filter(message__contains="resolved").exists())
        self.assertTrue(any(citizen.email in m.to for m in mail.outbox))

    def test_role_access_matrix(self):
        """Each role reaches its own area and is refused the others."""
        citizen = User.objects.create_user("c@example.com", PASSWORD)
        pages = {
            "citizen": reverse("dashboards:citizen"),
            "admin": reverse("dashboards:admin"),
            "manage": reverse("manage:list"),
            "analytics": reverse("dashboards:analytics"),
            "work": reverse("work:list"),
            "submit": reverse("complaints:submit"),
        }
        allowed = {
            citizen: {"citizen", "submit"},
            self.admin: {"admin", "manage", "analytics"},
            self.staff: {"work"},
        }
        for user, ok in allowed.items():
            self.client.force_login(user)
            for name, url in pages.items():
                with self.subTest(user=user.email, page=name):
                    self.assertEqual(self.client.get(url).status_code, 200 if name in ok else 403)

        self.client.logout()
        for name, url in pages.items():
            with self.subTest(user="anonymous", page=name):
                self.assertRedirects(self.client.get(url), f"{reverse('accounts:login')}?next={url}")

    def test_custom_404_page(self):
        with self.settings(DEBUG=False):
            response = self.client.get("/does-not-exist/")
        self.assertContains(response, "Page not found", status_code=404)

    def test_public_cards_show_the_citizens_photo(self):
        from .models import ComplaintImage

        citizen = User.objects.create_user("c@example.com", PASSWORD)
        complaint = Complaint.objects.create(reporter=citizen, title="Pothole", description="d", category="roads")
        ComplaintImage.objects.create(complaint=complaint, image=make_image(), uploaded_by=citizen)
        Complaint.objects.create(reporter=citizen, title="Dark lamp", description="d", category="electricity")
        for url in (reverse("complaints:public_list"), reverse("core:home")):
            with self.subTest(url=url):
                page = self.client.get(url)
                self.assertContains(page, complaint.images.get().image.url)
                self.assertContains(page, 'alt="Reported photo: Pothole"')
