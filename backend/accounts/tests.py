from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.test import RequestFactory, TestCase
from django.urls import reverse
from django.views import View

from .permissions import RoleRequiredMixin, role_required

User = get_user_model()
PASSWORD = "Strong-pass-123"


class UserModelTests(TestCase):
    def test_settings_use_custom_user(self):
        from .models import User as AccountsUser

        self.assertIs(User, AccountsUser)

    def test_create_user_defaults_to_citizen(self):
        user = User.objects.create_user("Ram@Example.COM", PASSWORD)
        self.assertEqual(user.email, "ram@example.com")
        self.assertEqual(user.role, User.Role.CITIZEN)
        self.assertTrue(user.is_citizen)
        self.assertFalse(user.is_staff)
        self.assertTrue(user.check_password(PASSWORD))
        self.assertNotEqual(user.password, PASSWORD)  # stored as a hash

    def test_create_superuser_is_admin(self):
        admin = User.objects.create_superuser("admin@example.com", PASSWORD)
        self.assertEqual(admin.role, User.Role.ADMIN)
        self.assertTrue(admin.is_superuser and admin.is_staff)

    def test_email_is_required(self):
        with self.assertRaises(ValueError):
            User.objects.create_user("", PASSWORD)


class RegistrationTests(TestCase):
    url = reverse("accounts:register")

    def data(self, **overrides):
        data = {
            "first_name": "Sita",
            "last_name": "Sharma",
            "email": "sita@example.com",
            "phone": "9812345678",
            "password1": PASSWORD,
            "password2": PASSWORD,
        }
        data.update(overrides)
        return data

    def test_page_loads(self):
        self.assertEqual(self.client.get(self.url).status_code, 200)

    def test_register_creates_citizen_and_logs_in(self):
        response = self.client.post(self.url, self.data())
        self.assertRedirects(response, reverse("dashboards:citizen"))
        user = User.objects.get(email="sita@example.com")
        self.assertEqual(user.role, User.Role.CITIZEN)
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)

    def test_cannot_choose_admin_role(self):
        self.client.post(self.url, self.data(role="admin"))
        self.assertEqual(User.objects.get().role, User.Role.CITIZEN)

    def test_duplicate_email_rejected_case_insensitive(self):
        User.objects.create_user("sita@example.com", PASSWORD)
        response = self.client.post(self.url, self.data(email="SITA@example.com"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "already exists")
        self.assertEqual(User.objects.count(), 1)

    def test_invalid_phone_and_mismatched_passwords_rejected(self):
        response = self.client.post(self.url, self.data(phone="12345", password2="other-pass-999"))
        form = response.context["form"]
        self.assertIn("phone", form.errors)
        self.assertIn("password2", form.errors)
        self.assertFalse(User.objects.exists())

    def test_logged_in_user_is_redirected(self):
        User.objects.create_user("a@example.com", PASSWORD)
        self.client.login(email="a@example.com", password=PASSWORD)
        self.assertRedirects(
            self.client.get(self.url), reverse("dashboards:home"), fetch_redirect_response=False
        )


class LoginLogoutTests(TestCase):
    def setUp(self):
        cache.clear()
        User.objects.create_user("hari@example.com", PASSWORD, first_name="Hari")

    def _post(self, password, email="hari@example.com"):
        return self.client.post(reverse("accounts:login"), {"username": email, "password": password})

    def test_login_blocked_after_five_wrong_passwords(self):
        for _ in range(5):
            self._post("wrong")
        response = self._post(PASSWORD)  # even the right password is refused now
        self.assertContains(response, "Too many failed login attempts")
        self.assertNotIn("_auth_user_id", self.client.session)
        # Another email is not affected.
        User.objects.create_user("sita@example.com", PASSWORD)
        self.assertEqual(self._post(PASSWORD, "SITA@example.com").status_code, 302)

    def test_successful_login_resets_the_counter(self):
        for _ in range(4):
            self._post("wrong")
        self.assertEqual(self._post(PASSWORD).status_code, 302)
        self.client.logout()
        for _ in range(4):
            self._post("wrong")
        self.assertEqual(self._post(PASSWORD).status_code, 302)

    def test_login_with_valid_credentials(self):
        response = self.client.post(
            reverse("accounts:login"), {"username": "HARI@example.com", "password": PASSWORD}
        )
        self.assertRedirects(response, reverse("dashboards:home"), fetch_redirect_response=False)

    def test_login_with_wrong_password(self):
        response = self.client.post(
            reverse("accounts:login"), {"username": "hari@example.com", "password": "wrong"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertContains(response, "correct email address and password")

    def test_logout(self):
        self.client.login(email="hari@example.com", password=PASSWORD)
        response = self.client.post(reverse("accounts:logout"))
        self.assertRedirects(response, reverse("core:home"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_header_shows_account_links(self):
        response = self.client.get(reverse("core:home"))
        self.assertContains(response, reverse("accounts:login"))
        self.client.login(email="hari@example.com", password=PASSWORD)
        response = self.client.get(reverse("core:home"))
        self.assertContains(response, "Log out")


class ProfileTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("gita@example.com", PASSWORD, first_name="Gita")
        User.objects.create_user("other@example.com", PASSWORD)

    def test_profile_requires_login(self):
        for name in ("accounts:profile", "accounts:profile_edit", "accounts:password_change"):
            url = reverse(name)
            self.assertRedirects(self.client.get(url), f"{reverse('accounts:login')}?next={url}")

    def test_profile_shows_user_details(self):
        self.client.login(email="gita@example.com", password=PASSWORD)
        response = self.client.get(reverse("accounts:profile"))
        self.assertContains(response, "gita@example.com")
        self.assertContains(response, "Citizen")

    def test_edit_profile(self):
        self.client.login(email="gita@example.com", password=PASSWORD)
        response = self.client.post(
            reverse("accounts:profile_edit"),
            {"first_name": "Gita", "last_name": "Thapa", "email": "gita@example.com", "phone": "9801112233"},
        )
        self.assertRedirects(response, reverse("accounts:profile"))
        self.user.refresh_from_db()
        self.assertEqual(self.user.last_name, "Thapa")
        self.assertEqual(self.user.phone, "9801112233")

    def test_cannot_take_another_users_email(self):
        self.client.login(email="gita@example.com", password=PASSWORD)
        response = self.client.post(
            reverse("accounts:profile_edit"),
            {"first_name": "Gita", "last_name": "Thapa", "email": "other@example.com", "phone": ""},
        )
        self.assertContains(response, "already exists")

    def test_edit_profile_cannot_change_role(self):
        self.client.login(email="gita@example.com", password=PASSWORD)
        self.client.post(
            reverse("accounts:profile_edit"),
            {"first_name": "Gita", "last_name": "T", "email": "gita@example.com", "role": "admin"},
        )
        self.user.refresh_from_db()
        self.assertEqual(self.user.role, User.Role.CITIZEN)

    def test_change_password(self):
        self.client.login(email="gita@example.com", password=PASSWORD)
        response = self.client.post(
            reverse("accounts:password_change"),
            {"old_password": PASSWORD, "new_password1": "New-strong-456", "new_password2": "New-strong-456"},
        )
        self.assertRedirects(response, reverse("accounts:profile"))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("New-strong-456"))


class RoleAccessTests(TestCase):
    """role_required and RoleRequiredMixin let in only the allowed roles."""

    def setUp(self):
        self.factory = RequestFactory()
        self.citizen = User.objects.create_user("c@example.com", PASSWORD)
        self.admin = User.objects.create_user("a@example.com", PASSWORD, role=User.Role.ADMIN)
        self.staff = User.objects.create_user("s@example.com", PASSWORD, role=User.Role.STAFF)

        @role_required(User.Role.ADMIN)
        def admin_only(request):
            return HttpResponse("ok")

        class StaffOnly(RoleRequiredMixin, View):
            allowed_roles = (User.Role.STAFF, User.Role.ADMIN)

            def get(self, request):
                return HttpResponse("ok")

        self.admin_only = admin_only
        self.staff_only = StaffOnly.as_view()

    def request(self, user):
        request = self.factory.get("/protected/")
        request.user = user
        return request

    def test_anonymous_is_sent_to_login(self):
        for view in (self.admin_only, self.staff_only):
            response = view(self.request(AnonymousUser()))
            self.assertEqual(response.status_code, 302)
            self.assertIn(reverse("accounts:login"), response.url)

    def test_decorator_allows_only_admin(self):
        self.assertEqual(self.admin_only(self.request(self.admin)).status_code, 200)
        for user in (self.citizen, self.staff):
            with self.assertRaises(PermissionDenied):
                self.admin_only(self.request(user))

    def test_mixin_allows_listed_roles(self):
        self.assertEqual(self.staff_only(self.request(self.staff)).status_code, 200)
        self.assertEqual(self.staff_only(self.request(self.admin)).status_code, 200)
        with self.assertRaises(PermissionDenied):
            self.staff_only(self.request(self.citizen))
