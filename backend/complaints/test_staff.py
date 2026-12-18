"""Tests for the department staff workflow (Phase 6)."""

import shutil
import tempfile

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from departments.models import Department, Municipality

from . import workflow
from .models import Complaint, ComplaintImage, ProgressUpdate
from .tests import make_image

User = get_user_model()
PASSWORD = "Strong-pass-123"
S = Complaint.Status
MEDIA = tempfile.mkdtemp(prefix="nv-test-media-")


@override_settings(MEDIA_ROOT=MEDIA)
class StaffWorkTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(MEDIA, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        m = Municipality.objects.get()
        self.roads = Department.objects.create(municipality=m, name="Roads")
        water = Department.objects.create(municipality=m, name="Water")
        self.admin = User.objects.create_user("a@example.com", PASSWORD, role=User.Role.ADMIN)
        self.staff = User.objects.create_user("s@example.com", PASSWORD, role=User.Role.STAFF, department=self.roads)
        self.colleague = User.objects.create_user("k@example.com", PASSWORD, role=User.Role.STAFF, department=self.roads)
        self.outsider = User.objects.create_user("w@example.com", PASSWORD, role=User.Role.STAFF, department=water)
        self.citizen = User.objects.create_user("c@example.com", PASSWORD)
        self.complaint = Complaint.objects.create(reporter=self.citizen, title="Pothole", description="d", category="roads")
        workflow.assign(self.complaint, self.roads, self.staff, self.admin)
        self.ref = self.complaint.reference_number
        self.client.force_login(self.staff)

    def act(self, action, data=None):
        return self.client.post(reverse("work:action", args=[self.ref, action]), data or {})

    def test_list_shows_department_work_only(self):
        Complaint.objects.create(reporter=self.citizen, title="Unassigned", description="d", category="roads")
        response = self.client.get(reverse("work:list"))
        self.assertContains(response, "Pothole")
        self.assertNotContains(response, "Unassigned")
        self.client.force_login(self.outsider)
        self.assertNotContains(self.client.get(reverse("work:list")), "Pothole")

    def test_mine_filter(self):
        other = Complaint.objects.create(reporter=self.citizen, title="Crack", description="d", category="roads")
        workflow.assign(other, self.roads, self.colleague, self.admin)
        response = self.client.get(reverse("work:list"), {"mine": "1"})
        self.assertContains(response, "Pothole")
        self.assertNotContains(response, "Crack")

    def test_other_department_cannot_open_or_act(self):
        self.client.force_login(self.outsider)
        self.assertEqual(self.client.get(reverse("work:detail", args=[self.ref])).status_code, 404)
        self.assertEqual(self.act("start").status_code, 404)

    def test_only_staff_role(self):
        for user in (self.citizen, self.admin):
            self.client.force_login(user)
            self.assertEqual(self.client.get(reverse("work:list")).status_code, 403)

    def test_full_flow_start_progress_resolve(self):
        self.act("start")
        self.assertEqual(Complaint.objects.get().status, S.IN_PROGRESS)

        response = self.act("progress", {"note": "Materials ordered.", "photos": [make_image()]})
        self.assertRedirects(response, reverse("work:detail", args=[self.ref]))
        self.assertEqual(ProgressUpdate.objects.get().note, "Materials ordered.")
        self.assertEqual(ComplaintImage.objects.get().image_type, ComplaintImage.ImageType.PROGRESS)

        response = self.act("resolve", {"remarks": "Pothole filled and levelled.", "photos": [make_image("after.jpg")]})
        self.assertRedirects(response, reverse("work:detail", args=[self.ref]))
        c = Complaint.objects.get()
        self.assertEqual(c.status, S.RESOLVED)
        self.assertEqual(c.images.filter(image_type=ComplaintImage.ImageType.RESOLUTION).count(), 1)
        self.assertEqual(c.history.last().remarks, "Pothole filled and levelled.")

        # The citizen sees the progress note, resolution remarks and the after-repair photo.
        self.client.force_login(self.citizen)
        page = self.client.get(reverse("complaints:my_detail", args=[self.ref]))
        for text in ("Materials ordered.", "Pothole filled and levelled.", "After-repair photo"):
            self.assertContains(page, text)

    def test_resolve_requires_remarks_and_photo(self):
        response = self.act("resolve", {"remarks": "Done"})
        self.assertEqual(response.status_code, 400)
        response = self.act("resolve", {"remarks": "", "photos": [make_image()]})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Complaint.objects.get().status, S.ASSIGNED)
        self.assertFalse(ComplaintImage.objects.exists())

    def test_cannot_act_on_closed_work(self):
        self.act("resolve", {"remarks": "Done", "photos": [make_image()]})
        self.assertEqual(self.act("progress", {"note": "late"}).status_code, 400)
        self.act("start")  # not assigned any more: error message, no change
        self.assertEqual(Complaint.objects.get().status, S.RESOLVED)
        self.assertEqual(self.client.get(reverse("work:list"), {"tab": "resolved"}).context["page"].paginator.count, 1)

    def test_any_department_member_can_work_on_it(self):
        self.client.force_login(self.colleague)
        self.act("start")
        self.assertEqual(Complaint.objects.get().status, S.IN_PROGRESS)
