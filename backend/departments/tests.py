from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Department, Municipality

User = get_user_model()
PASSWORD = "Strong-pass-123"


class SeedTests(TestCase):
    def test_bharatpur_is_seeded(self):
        m = Municipality.objects.get(name="Bharatpur Metropolitan City")
        self.assertEqual((m.district, m.province), ("Chitwan", "Bagmati"))


class AdminOnlyTests(TestCase):
    def test_pages_are_admin_only(self):
        dept = Department.objects.create(municipality=Municipality.objects.get(), name="Roads")
        staff = User.objects.create_user("s@example.com", PASSWORD, role=User.Role.STAFF, department=dept)
        urls = [
            reverse("departments:list"), reverse("departments:create"), reverse("departments:edit", args=[dept.pk]),
            reverse("departments:staff_list"), reverse("departments:staff_create"),
            reverse("departments:staff_edit", args=[staff.pk]),
        ]
        citizen = User.objects.create_user("c@example.com", PASSWORD)
        for url in urls:
            with self.subTest(url=url):
                self.client.logout()
                self.assertEqual(self.client.get(url).status_code, 302)  # to login
                for user in (citizen, staff):
                    self.client.force_login(user)
                    self.assertEqual(self.client.get(url).status_code, 403)


class DepartmentManagementTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user("a@example.com", PASSWORD, role=User.Role.ADMIN)
        self.client.force_login(self.admin)
        self.municipality = Municipality.objects.get()

    def test_create_and_list_department(self):
        response = self.client.post(reverse("departments:create"), {
            "municipality": self.municipality.pk, "name": "Roads Department",
            "description": "Roads and footpaths", "contact_email": "roads@example.com",
            "contact_phone": "056-123456", "is_active": "on",
        })
        self.assertRedirects(response, reverse("departments:list"))
        dept = Department.objects.get()
        self.assertTrue(dept.is_active)
        self.assertContains(self.client.get(reverse("departments:list")), "Roads Department")

    def test_duplicate_name_rejected(self):
        Department.objects.create(municipality=self.municipality, name="Water Supply")
        response = self.client.post(reverse("departments:create"), {
            "municipality": self.municipality.pk, "name": "Water Supply",
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Department.objects.count(), 1)

    def test_edit_and_deactivate(self):
        dept = Department.objects.create(municipality=self.municipality, name="Drainage")
        response = self.client.post(reverse("departments:edit", args=[dept.pk]), {
            "municipality": self.municipality.pk, "name": "Drainage and Sanitation",
        })  # unchecked box = inactive
        self.assertRedirects(response, reverse("departments:list"))
        dept.refresh_from_db()
        self.assertEqual(dept.name, "Drainage and Sanitation")
        self.assertFalse(dept.is_active)


class StaffManagementTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user("a@example.com", PASSWORD, role=User.Role.ADMIN)
        self.client.force_login(self.admin)
        self.dept = Department.objects.create(municipality=Municipality.objects.get(), name="Roads")

    def staff_data(self, **overrides):
        data = {
            "first_name": "Ram", "last_name": "Karki", "email": "ram@example.com", "phone": "9812345678",
            "department": self.dept.pk, "password1": PASSWORD, "password2": PASSWORD,
        }
        data.update(overrides)
        return data

    def test_create_staff_account(self):
        response = self.client.post(reverse("departments:staff_create"), self.staff_data())
        self.assertRedirects(response, reverse("departments:staff_list"))
        staff = User.objects.get(email="ram@example.com")
        self.assertEqual(staff.role, User.Role.STAFF)
        self.assertEqual(staff.department, self.dept)
        self.assertTrue(staff.check_password(PASSWORD))
        self.assertTrue(self.client.login(email="ram@example.com", password=PASSWORD))

    def test_department_required_and_must_be_active(self):
        response = self.client.post(reverse("departments:staff_create"), self.staff_data(department=""))
        self.assertIn("department", response.context["form"].errors)
        inactive = Department.objects.create(municipality=self.dept.municipality, name="Old", is_active=False)
        response = self.client.post(reverse("departments:staff_create"), self.staff_data(department=inactive.pk))
        self.assertIn("department", response.context["form"].errors)

    def test_duplicate_email_rejected(self):
        User.objects.create_user("ram@example.com", PASSWORD)
        response = self.client.post(reverse("departments:staff_create"), self.staff_data(email="RAM@example.com"))
        self.assertContains(response, "already exists")

    def test_edit_and_deactivate_staff(self):
        staff = User.objects.create_user("s@example.com", PASSWORD, role=User.Role.STAFF, department=self.dept, first_name="S")
        other = Department.objects.create(municipality=self.dept.municipality, name="Water")
        response = self.client.post(reverse("departments:staff_edit", args=[staff.pk]), {
            "first_name": "Sita", "last_name": "Rai", "email": "s@example.com", "phone": "", "department": other.pk,
        })
        self.assertRedirects(response, reverse("departments:staff_list"))
        staff.refresh_from_db()
        self.assertEqual((staff.department, staff.is_active), (other, False))
        self.assertFalse(self.client.login(email="s@example.com", password=PASSWORD))

    def test_edit_page_only_for_staff_accounts(self):
        citizen = User.objects.create_user("c@example.com", PASSWORD)
        self.assertEqual(self.client.get(reverse("departments:staff_edit", args=[citizen.pk])).status_code, 404)

    def test_staff_list_filter(self):
        User.objects.create_user("s1@example.com", PASSWORD, role=User.Role.STAFF, department=self.dept, first_name="Inroads")
        other = Department.objects.create(municipality=self.dept.municipality, name="Water")
        User.objects.create_user("s2@example.com", PASSWORD, role=User.Role.STAFF, department=other, first_name="Inwater")
        response = self.client.get(reverse("departments:staff_list"), {"department": self.dept.pk})
        self.assertContains(response, "Inroads")
        self.assertNotContains(response, "Inwater")
