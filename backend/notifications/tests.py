from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase
from django.urls import reverse

from complaints import workflow
from complaints.models import Complaint
from departments.models import Department, Municipality

from .models import Notification

User = get_user_model()
PASSWORD = "Strong-pass-123"


class NotificationFlowTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user("a@example.com", PASSWORD, role=User.Role.ADMIN)
        self.citizen = User.objects.create_user("c@example.com", PASSWORD)
        self.dept = Department.objects.create(municipality=Municipality.objects.get(), name="Roads")
        self.staff = User.objects.create_user("s@example.com", PASSWORD, role=User.Role.STAFF, department=self.dept)
        self.staff2 = User.objects.create_user("t@example.com", PASSWORD, role=User.Role.STAFF, department=self.dept)
        self.c = Complaint.objects.create(reporter=self.citizen, title="Pothole", description="d", category="roads")

    def messages_for(self, user):
        return list(user.notifications.values_list("message", flat=True))

    def test_status_change_and_rejection_notify_citizen(self):
        workflow.change_status(self.c, Complaint.Status.REJECTED, self.admin, "Duplicate")
        n = self.citizen.notifications.get()
        self.assertIn("Rejected", n.message)
        self.assertIn("Duplicate", n.message)
        self.assertEqual(n.url, reverse("complaints:my_detail", args=[self.c.reference_number]))

    def test_assign_notifies_citizen_and_department(self):
        workflow.assign(self.c, self.dept, None, self.admin)
        self.assertEqual(len(self.messages_for(self.citizen)), 1)
        for staff in (self.staff, self.staff2):  # no named person: whole department
            n = staff.notifications.get()
            self.assertEqual(n.url, reverse("work:detail", args=[self.c.reference_number]))
        self.assertFalse(self.admin.notifications.exists())

    def test_assign_to_person_notifies_only_them(self):
        workflow.assign(self.c, self.dept, self.staff, self.admin)
        self.assertTrue(self.staff.notifications.exists())
        self.assertFalse(self.staff2.notifications.exists())

    def test_list_open_and_mark_read(self):
        workflow.change_status(self.c, Complaint.Status.UNDER_REVIEW, self.admin)
        n = self.citizen.notifications.get()
        self.client.force_login(self.citizen)
        response = self.client.get(reverse("core:home"))
        self.assertContains(response, "1 unread")
        self.assertContains(self.client.get(reverse("notifications:list")), "Under Review")
        response = self.client.post(reverse("notifications:open", args=[n.pk]))
        self.assertRedirects(response, n.url)
        n.refresh_from_db()
        self.assertTrue(n.is_read)

    def test_mark_all_read_and_privacy(self):
        workflow.change_status(self.c, Complaint.Status.UNDER_REVIEW, self.admin)
        n = self.citizen.notifications.get()
        self.client.force_login(self.staff)
        self.assertEqual(self.client.post(reverse("notifications:open", args=[n.pk])).status_code, 404)
        self.client.force_login(self.citizen)
        self.client.post(reverse("notifications:read_all"))
        self.assertFalse(Notification.objects.filter(is_read=False).exists())

    def test_login_required(self):
        self.assertEqual(self.client.get(reverse("notifications:list")).status_code, 302)

    def test_email_is_sent_too(self):
        workflow.change_status(self.c, Complaint.Status.UNDER_REVIEW, self.admin)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["c@example.com"])
        self.assertIn(f"/complaints/mine/{self.c.reference_number}/", mail.outbox[0].body)
