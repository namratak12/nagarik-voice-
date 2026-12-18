"""Tests for the administrator complaint workflow (Phase 5)."""

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from departments.models import Department, Municipality

from . import workflow
from .models import Assignment, Complaint, Location

User = get_user_model()
PASSWORD = "Strong-pass-123"
S = Complaint.Status


class Base(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user("a@example.com", PASSWORD, role=User.Role.ADMIN, first_name="Admin")
        self.citizen = User.objects.create_user("c@example.com", PASSWORD, first_name="Hari", phone="9800000001")
        municipality = Municipality.objects.get()
        self.roads = Department.objects.create(municipality=municipality, name="Roads Department")
        self.water = Department.objects.create(municipality=municipality, name="Water Supply")
        self.roads_staff = User.objects.create_user(
            "r@example.com", PASSWORD, role=User.Role.STAFF, department=self.roads, first_name="Roshan"
        )
        self.water_staff = User.objects.create_user(
            "w@example.com", PASSWORD, role=User.Role.STAFF, department=self.water, first_name="Wangmo"
        )
        self.complaint = Complaint.objects.create(
            reporter=self.citizen, title="Pothole", description="Deep", category="roads"
        )
        Location.objects.create(complaint=self.complaint, address="Chaubiskothi")
        self.ref = self.complaint.reference_number

    def action(self, name, data):
        return self.client.post(reverse("manage:action", args=[self.ref, name]), data)


class WorkflowTests(Base):
    def test_change_status_records_history(self):
        workflow.change_status(self.complaint, S.UNDER_REVIEW, self.admin, "Checking")
        entry = self.complaint.history.get()
        self.assertEqual((entry.old_status, entry.new_status, entry.changed_by), (S.SUBMITTED, S.UNDER_REVIEW, self.admin))

    def test_illegal_transition(self):
        for target in (S.RESOLVED, S.ASSIGNED, S.IN_PROGRESS):
            with self.assertRaises(ValidationError):
                workflow.change_status(self.complaint, target, self.admin)
        self.assertEqual(Complaint.objects.get().status, S.SUBMITTED)

    def test_reject_needs_reason_and_can_be_undone(self):
        with self.assertRaises(ValidationError):
            workflow.change_status(self.complaint, S.REJECTED, self.admin, "  ")
        workflow.change_status(self.complaint, S.REJECTED, self.admin, "Duplicate of NV-2026-000001")
        self.assertEqual(self.complaint.rejection_reason, "Duplicate of NV-2026-000001")
        workflow.change_status(self.complaint, S.UNDER_REVIEW, self.admin, "Rejected by mistake")
        self.complaint.refresh_from_db()
        self.assertEqual((self.complaint.status, self.complaint.rejection_reason), (S.UNDER_REVIEW, ""))

    def test_assign_and_reassign(self):
        workflow.assign(self.complaint, self.roads, self.roads_staff, self.admin, "Urgent")
        self.complaint.refresh_from_db()
        self.assertEqual(
            (self.complaint.status, self.complaint.department, self.complaint.assigned_to),
            (S.ASSIGNED, self.roads, self.roads_staff),
        )
        workflow.assign(self.complaint, self.water, None, self.admin)
        self.complaint.refresh_from_db()
        self.assertEqual((self.complaint.department, self.complaint.assigned_to), (self.water, None))
        self.assertEqual(Assignment.objects.count(), 2)
        remarks = [h.remarks for h in self.complaint.history.all()]
        self.assertEqual(remarks, ["Assigned to Roads Department.", "Reassigned to Water Supply."])
        self.assertNotIn("Roshan", " ".join(remarks))  # staff names stay private

    def test_assign_rules(self):
        with self.assertRaises(ValidationError):  # staff from another department
            workflow.assign(self.complaint, self.roads, self.water_staff, self.admin)
        self.water.is_active = False
        with self.assertRaises(ValidationError):  # inactive department
            workflow.assign(self.complaint, self.water, None, self.admin)
        self.complaint.status = S.REJECTED
        with self.assertRaises(ValidationError):  # rejected complaint
            workflow.assign(self.complaint, self.roads, None, self.admin)
        self.assertFalse(Assignment.objects.exists())


class ManagePagesTests(Base):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.admin)

    def test_admin_only(self):
        urls = [reverse("manage:list"), reverse("manage:detail", args=[self.ref])]
        for user in (self.citizen, self.roads_staff):
            self.client.force_login(user)
            for url in urls:
                self.assertEqual(self.client.get(url).status_code, 403)
            self.assertEqual(self.action("status", {"new_status": "rejected", "remarks": "x"}).status_code, 403)
        self.assertEqual(Complaint.objects.get().status, S.SUBMITTED)

    def test_list_shows_all_and_filters(self):
        other = Complaint.objects.create(reporter=self.citizen, title="Leaking tap", description="d", category="water")
        response = self.client.get(reverse("manage:list"))
        self.assertContains(response, "Pothole")
        self.assertContains(response, "Leaking tap")
        response = self.client.get(reverse("manage:list"), {"category": "water"})
        self.assertNotContains(response, "Pothole")
        response = self.client.get(reverse("manage:list"), {"q": self.ref})
        self.assertContains(response, "Pothole")
        self.assertNotContains(response, "Leaking tap")
        response = self.client.get(reverse("manage:list"), {"q": "chaubis"})  # address search
        self.assertContains(response, "Pothole")
        workflow.assign(other, self.water, None, self.admin)
        response = self.client.get(reverse("manage:list"), {"department": "none"})
        self.assertContains(response, "Pothole")
        self.assertNotContains(response, "Leaking tap")
        response = self.client.get(reverse("manage:list"), {"queue": "active"})
        self.assertContains(response, "Leaking tap")
        self.assertNotContains(response, "Pothole")

    def test_bad_filter_values_ignored(self):
        response = self.client.get(reverse("manage:list"), {"status": "x", "department": "abc", "page": "-1"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["page"].paginator.count, 1)

    def test_detail_shows_reporter_contact_for_admin(self):
        response = self.client.get(reverse("manage:detail", args=[self.ref]))
        self.assertContains(response, "c@example.com")
        self.assertContains(response, "9800000001")

    def test_review_then_reject_with_reason(self):
        self.assertRedirects(self.action("status", {"new_status": "under_review", "remarks": ""}),
                             reverse("manage:detail", args=[self.ref]))
        response = self.action("status", {"new_status": "rejected", "remarks": ""})
        self.assertEqual(response.status_code, 400)
        self.assertContains(response, "reason for rejecting", status_code=400)
        self.action("status", {"new_status": "rejected", "remarks": "Not a public area."})
        self.complaint.refresh_from_db()
        self.assertEqual((self.complaint.status, self.complaint.rejection_reason), (S.REJECTED, "Not a public area."))

    def test_disallowed_status_via_post(self):
        response = self.action("status", {"new_status": "resolved", "remarks": ""})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Complaint.objects.get().status, S.SUBMITTED)

    def test_set_priority(self):
        self.action("priority", {"priority": "high"})
        self.assertEqual(Complaint.objects.get().priority, "high")
        self.assertEqual(self.action("priority", {"priority": "extreme"}).status_code, 400)

    def test_assign_via_page(self):
        response = self.action("assign", {"department": self.roads.pk, "staff": self.roads_staff.pk, "note": "Fix soon"})
        self.assertRedirects(response, reverse("manage:detail", args=[self.ref]))
        self.complaint.refresh_from_db()
        self.assertEqual((self.complaint.status, self.complaint.assigned_to), (S.ASSIGNED, self.roads_staff))

    def test_reassign_form_preselects_current_assignment(self):
        workflow.assign(self.complaint, self.roads, self.roads_staff, self.admin)
        form = self.client.get(reverse("manage:detail", args=[self.ref])).context["assign_form"]
        self.assertEqual(form["department"].value(), self.roads.pk)
        self.assertEqual(form["staff"].value(), str(self.roads_staff.pk))

    def test_assign_wrong_staff_rejected(self):
        response = self.action("assign", {"department": self.roads.pk, "staff": self.water_staff.pk})
        self.assertEqual(response.status_code, 400)
        self.assertContains(response, "not a member", status_code=400)
        self.assertFalse(Assignment.objects.exists())

    def test_get_on_action_not_allowed(self):
        response = self.client.get(reverse("manage:action", args=[self.ref, "status"]))
        self.assertEqual(response.status_code, 405)


class CitizenSeesAdminDecisionsTests(Base):
    def test_rejection_reason_and_department_visible_to_citizen(self):
        workflow.assign(self.complaint, self.roads, self.roads_staff, self.admin)
        self.client.force_login(self.citizen)
        url = reverse("complaints:my_detail", args=[self.ref])
        response = self.client.get(url)
        self.assertContains(response, "Roads Department")
        self.assertNotContains(response, "Roshan")
        workflow.change_status(self.complaint, S.UNDER_REVIEW, self.admin)
        workflow.change_status(self.complaint, S.REJECTED, self.admin, "Duplicate report.")
        self.assertContains(self.client.get(url), "Duplicate report.")
