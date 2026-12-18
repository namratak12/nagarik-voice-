"""Citizen feedback and reopening (Phase 7)."""

import shutil
import tempfile

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from departments.models import Department, Municipality

from . import workflow
from .models import Complaint, Feedback
from .tests import make_image

User = get_user_model()
PASSWORD = "Strong-pass-123"
S = Complaint.Status
MEDIA = tempfile.mkdtemp(prefix="nv-test-media-")


@override_settings(MEDIA_ROOT=MEDIA)
class FeedbackTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(MEDIA, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        self.admin = User.objects.create_user("a@example.com", PASSWORD, role=User.Role.ADMIN)
        self.citizen = User.objects.create_user("c@example.com", PASSWORD)
        self.dept = Department.objects.create(municipality=Municipality.objects.get(), name="Roads")
        self.staff = User.objects.create_user("s@example.com", PASSWORD, role=User.Role.STAFF, department=self.dept)
        self.c = Complaint.objects.create(reporter=self.citizen, title="Pothole", description="d", category="roads")
        workflow.assign(self.c, self.dept, self.staff, self.admin)
        workflow.resolve(self.c, self.staff, "Filled", [make_image()])
        self.url = reverse("complaints:feedback", args=[self.c.reference_number])
        self.detail = reverse("complaints:my_detail", args=[self.c.reference_number])
        self.client.force_login(self.citizen)

    def test_form_shown_only_when_resolved(self):
        self.assertContains(self.client.get(self.detail), "Was the problem fixed?")
        workflow.give_feedback(self.c, self.citizen, True, 5)
        self.assertNotContains(self.client.get(self.detail), "Was the problem fixed?")

    def test_confirm_fixed(self):
        response = self.client.post(self.url, {"is_resolved": "yes", "rating": "5", "comment": "Great"})
        self.assertRedirects(response, self.detail)
        self.assertEqual(Complaint.objects.get().status, S.RESOLVED)
        self.assertTrue(Feedback.objects.get().is_resolved)
        self.assertTrue(self.admin.notifications.filter(message__contains="confirmed").exists())

    def test_not_fixed_reopens_and_notifies(self):
        response = self.client.post(self.url, {"is_resolved": "no", "rating": "2", "comment": "Still a hole"})
        self.assertRedirects(response, self.detail)
        c = Complaint.objects.get()
        self.assertEqual(c.status, S.REOPENED)
        self.assertIn("Still a hole", c.history.last().remarks)
        self.assertTrue(self.admin.notifications.filter(message__contains="reopened").exists())
        self.assertTrue(self.staff.notifications.filter(message__contains="reopened").exists())

    def test_not_fixed_requires_comment(self):
        response = self.client.post(self.url, {"is_resolved": "no", "rating": "2", "comment": ""})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Complaint.objects.get().status, S.RESOLVED)

    def test_only_once_per_resolution(self):
        self.client.post(self.url, {"is_resolved": "yes", "rating": "4"})
        self.client.post(self.url, {"is_resolved": "no", "rating": "1", "comment": "changed my mind"})
        self.assertEqual(Feedback.objects.count(), 1)
        self.assertEqual(Complaint.objects.get().status, S.RESOLVED)

    def test_feedback_again_after_reopen_and_new_resolution(self):
        self.client.post(self.url, {"is_resolved": "no", "rating": "1", "comment": "Not fixed"})
        c = Complaint.objects.get()
        workflow.assign(c, self.dept, self.staff, self.admin)
        workflow.resolve(c, self.staff, "Fixed properly", [make_image()])
        self.assertTrue(workflow.can_give_feedback(c, self.citizen))

    def test_other_users_cannot_give_feedback(self):
        other = User.objects.create_user("o@example.com", PASSWORD)
        self.client.force_login(other)
        self.assertEqual(self.client.post(self.url, {"is_resolved": "yes", "rating": "5"}).status_code, 404)
        self.client.force_login(self.staff)
        self.assertEqual(self.client.post(self.url, {"is_resolved": "yes", "rating": "5"}).status_code, 403)

    def test_admin_sees_feedback(self):
        workflow.give_feedback(self.c, self.citizen, False, 2, "Water still collects")
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse("manage:detail", args=[self.c.reference_number])), "Water still collects")
