"""Public map, search, CSV export and duplicate detection (Phase 8)."""

import csv
import io
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .duplicates import possible_duplicates
from .models import Complaint, Location

User = get_user_model()
PASSWORD = "Strong-pass-123"


def add(reporter, title, lat="27.676600", lng="84.434600", ward=4, **kw):
    c = Complaint.objects.create(reporter=reporter, title=title, description="d", category=kw.pop("category", "roads"), **kw)
    Location.objects.create(complaint=c, address=f"{title} street", ward_number=ward, latitude=lat, longitude=lng)
    return c


class PublicMapAndSearchTests(TestCase):
    def setUp(self):
        self.citizen = User.objects.create_user("secret@example.com", PASSWORD, first_name="Secretname")
        self.a = add(self.citizen, "Pothole", ward=4)
        self.b = add(self.citizen, "Streetlight", category="electricity", ward=7)
        add(self.citizen, "Spam", status=Complaint.Status.REJECTED)

    def test_map_points_are_public_and_safe(self):
        response = self.client.get(reverse("complaints:map"))
        refs = {p["ref"] for p in response.context["points"]}
        self.assertEqual(refs, {self.a.reference_number, self.b.reference_number})
        self.assertEqual(set(response.context["points"][0]), {"ref", "title", "category", "status", "status_label", "place", "lat", "lng", "date"})
        self.assertNotContains(response, "secret@example.com")
        self.assertNotContains(response, "Secretname")
        self.assertContains(response, "js/issue-map.js")

    def test_map_filters(self):
        response = self.client.get(reverse("complaints:map"), {"category": "electricity"})
        self.assertEqual([p["ref"] for p in response.context["points"]], [self.b.reference_number])

    def test_search_and_ward(self):
        url = reverse("complaints:public_list")
        self.assertEqual(self.client.get(url, {"q": "pothole"}).context["page"].paginator.count, 1)
        self.assertEqual(self.client.get(url, {"q": self.b.reference_number}).context["page"].paginator.count, 1)
        self.assertEqual(self.client.get(url, {"ward": "7"}).context["page"].paginator.count, 1)
        self.assertEqual(self.client.get(url, {"ward": "x"}).context["page"].paginator.count, 2)


class ExportTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user("a@example.com", PASSWORD, role=User.Role.ADMIN)
        citizen = User.objects.create_user("c@example.com", PASSWORD)
        add(citizen, "Pothole")
        add(citizen, "=HYPERLINK(evil)", category="water")
        self.url = reverse("manage:export")

    def rows(self, response):
        return list(csv.reader(io.StringIO(response.content.decode("utf-8-sig"))))

    def test_admin_only(self):
        self.assertEqual(self.client.get(self.url).status_code, 302)
        self.client.force_login(User.objects.create_user("x@example.com", PASSWORD))
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_csv_follows_filters_and_is_safe(self):
        self.client.force_login(self.admin)
        response = self.client.get(self.url)
        self.assertEqual(response["Content-Type"], "text/csv; charset=utf-8")
        rows = self.rows(response)
        self.assertEqual(rows[0][0], "Reference")
        self.assertEqual(len(rows), 3)
        self.assertIn("'=HYPERLINK(evil)", [r[1] for r in rows])  # formula neutralised
        self.assertEqual(len(self.rows(self.client.get(self.url, {"category": "roads"}))), 2)

    def test_date_filter(self):
        self.client.force_login(self.admin)
        tomorrow = (timezone.localdate() + timedelta(days=1)).isoformat()
        self.assertEqual(len(self.rows(self.client.get(self.url, {"date_from": tomorrow}))), 1)
        response = self.client.get(reverse("manage:list"), {"date_to": "2026-13-40"})  # invalid date ignored
        self.assertEqual(response.context["page"].paginator.count, 2)


class DuplicateTests(TestCase):
    def setUp(self):
        self.citizen = User.objects.create_user("c@example.com", PASSWORD)
        self.original = add(self.citizen, "Pothole A")

    def test_nearby_same_category_found(self):
        near = add(self.citizen, "Pothole B", lat="27.677000", lng="84.434600")  # ~45 m
        found = possible_duplicates(self.original)
        self.assertEqual(found, [near])
        self.assertLess(found[0].distance_m, 60)

    def test_not_duplicates(self):
        add(self.citizen, "Far", lat="27.690000")                       # ~1.5 km
        add(self.citizen, "Other category", category="water")
        add(self.citizen, "Rejected", status=Complaint.Status.REJECTED)
        old = add(self.citizen, "Old")
        Complaint.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=60))
        self.assertEqual(possible_duplicates(self.original), [])

    def test_shown_on_admin_page(self):
        add(self.citizen, "Pothole B", lat="27.677000")
        admin = User.objects.create_user("a@example.com", PASSWORD, role=User.Role.ADMIN)
        self.client.force_login(admin)
        response = self.client.get(reverse("manage:detail", args=[self.original.reference_number]))
        self.assertContains(response, "Possible duplicates")
        self.assertContains(response, "Pothole B")


class MapTests(TestCase):
    """Free Leaflet + OpenStreetMap maps; the admin map shows every located complaint."""

    def test_pages_send_the_referrer_that_openstreetmap_requires(self):
        # With "same-origin" browsers send no Referer to the tile server and every tile shows "Access blocked".
        response = self.client.get(reverse("complaints:map"))
        self.assertEqual(response["Referrer-Policy"], "strict-origin-when-cross-origin")

    def setUp(self):
        self.admin = User.objects.create_user("a@example.com", PASSWORD, role=User.Role.ADMIN)
        self.citizen = User.objects.create_user("c@example.com", PASSWORD)
        self.open = self.located("Pothole", Complaint.Status.SUBMITTED)
        self.rejected = self.located("Not real", Complaint.Status.REJECTED)

    def located(self, title, status):
        complaint = Complaint.objects.create(reporter=self.citizen, title=title, description="d",
                                             category="roads", status=status)
        Location.objects.create(complaint=complaint, address="Chowk", latitude="27.680000", longitude="84.430000")
        return complaint

    def test_maps_use_leaflet_without_api_keys(self):
        page = self.client.get(reverse("complaints:map"))
        self.assertContains(page, "vendor/leaflet/leaflet.js")
        self.assertNotContains(page, "google")

    def test_admin_map_shows_all_complaints_with_links(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("manage:map"))
        refs = {p["ref"]: p for p in response.context["points"]}
        self.assertEqual(set(refs), {self.open.reference_number, self.rejected.reference_number})
        self.assertEqual(refs[self.open.reference_number]["url"],
                         reverse("manage:detail", args=[self.open.reference_number]))
        self.assertEqual(refs[self.open.reference_number]["lat"], 27.68)

    def test_admin_map_uses_list_filters(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("manage:map"), {"status": "rejected"})
        self.assertEqual([p["ref"] for p in response.context["points"]], [self.rejected.reference_number])

    def test_admin_map_is_admin_only(self):
        self.client.force_login(self.citizen)
        self.assertEqual(self.client.get(reverse("manage:map")).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get(reverse("manage:map")).status_code, 302)
