import io
import shutil
import tempfile

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from .models import Complaint, ComplaintImage, Location, StatusHistory

User = get_user_model()
PASSWORD = "Strong-pass-123"
TEMP_MEDIA = tempfile.mkdtemp(prefix="nv-test-media-")


def make_image(name="photo.jpg", fmt="JPEG", size=(40, 30)):
    buffer = io.BytesIO()
    Image.new("RGB", size, "gray").save(buffer, fmt)
    content_type = {"JPEG": "image/jpeg", "PNG": "image/png", "GIF": "image/gif", "WEBP": "image/webp"}[fmt]
    return SimpleUploadedFile(name, buffer.getvalue(), content_type=content_type)


def make_complaint(reporter, **kwargs):
    data = {"title": "Pothole near school", "description": "Deep pothole.", "category": "roads"}
    data.update(kwargs)
    return Complaint.objects.create(reporter=reporter, **data)


class ComplaintModelTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("c@example.com", "Strong-pass-123")

    def test_reference_number_is_generated_and_unique(self):
        a = make_complaint(self.user)
        b = make_complaint(self.user)
        self.assertRegex(a.reference_number, r"^NV-\d{4}-\d{6}$")
        self.assertNotEqual(a.reference_number, b.reference_number)
        a.refresh_from_db()
        self.assertTrue(a.reference_number)

    def test_defaults(self):
        c = make_complaint(self.user)
        self.assertEqual(c.status, Complaint.Status.SUBMITTED)
        self.assertEqual(c.priority, Complaint.Priority.MEDIUM)

    def test_public_excludes_rejected(self):
        make_complaint(self.user, status=Complaint.Status.REJECTED)
        visible = make_complaint(self.user)
        self.assertEqual(list(Complaint.public()), [visible])

    def test_location_str(self):
        loc = Location.objects.create(complaint=make_complaint(self.user), address="Narayangadh Chowk", ward_number=3)
        self.assertEqual(str(loc), "Narayangadh Chowk, Ward 3")


class PublicListTests(TestCase):
    url = reverse("complaints:public_list")

    def setUp(self):
        self.user = User.objects.create_user(
            "private.person@example.com", "Strong-pass-123",
            first_name="Secretname", last_name="Hidden", phone="9811122233",
        )
        self.road = make_complaint(self.user, title="Broken road", category="roads")
        Location.objects.create(complaint=self.road, address="Bharatpur Height", ward_number=4)
        self.light = make_complaint(
            self.user, title="Streetlight out", category="electricity", status=Complaint.Status.RESOLVED
        )
        self.rejected = make_complaint(self.user, title="Spam report", status=Complaint.Status.REJECTED)

    def test_lists_public_complaints_only(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Broken road")
        self.assertContains(response, "Streetlight out")
        self.assertContains(response, self.road.reference_number)
        self.assertContains(response, "Bharatpur Height, Ward 4")
        self.assertNotContains(response, "Spam report")

    def test_reporter_details_are_hidden(self):
        response = self.client.get(self.url)
        for private in ("private.person@example.com", "Secretname", "Hidden", "9811122233"):
            self.assertNotContains(response, private)

    def test_filter_by_category_and_status(self):
        response = self.client.get(self.url, {"category": "electricity"})
        self.assertContains(response, "Streetlight out")
        self.assertNotContains(response, "Broken road")

        response = self.client.get(self.url, {"status": "submitted"})
        self.assertContains(response, "Broken road")
        self.assertNotContains(response, "Streetlight out")

    def test_rejected_cannot_be_shown_by_filter(self):
        response = self.client.get(self.url, {"status": "rejected"})
        self.assertNotContains(response, "Spam report")
        self.assertEqual(response.context["filters"]["status"], "")

    def test_invalid_filter_values_are_ignored(self):
        response = self.client.get(self.url, {"category": "<script>", "page": "abc"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["page"].paginator.count, 2)

    def test_empty_state(self):
        Complaint.objects.all().delete()
        self.assertContains(self.client.get(self.url), "Nothing has been reported yet")

    def test_pagination(self):
        for i in range(13):
            make_complaint(self.user, title=f"Extra {i}")
        response = self.client.get(self.url, {"page": 2})
        self.assertEqual(response.context["page"].number, 2)
        self.assertContains(response, "Page 2 of 2")


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class SubmitComplaintTests(TestCase):
    url = reverse("complaints:submit")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        self.citizen = User.objects.create_user("c@example.com", PASSWORD)
        self.client.force_login(self.citizen)

    def data(self, **overrides):
        data = {
            "title": "Deep pothole",
            "category": "roads",
            "description": "Large pothole in the middle of the road.",
            "photos": [make_image()],
            "address": "Narayangadh Chowk",
            "ward_number": "4",
            "latitude": "27.676600",
            "longitude": "84.434600",
        }
        data.update(overrides)
        return data

    def test_page_loads_with_map(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'enctype="multipart/form-data"')
        self.assertContains(response, "vendor/leaflet/leaflet.js")
        self.assertContains(response, "js/location-picker.js")

    def test_only_citizens_can_submit(self):
        self.client.logout()
        self.assertRedirects(self.client.get(self.url), f"{reverse('accounts:login')}?next={self.url}")
        for role in (User.Role.ADMIN, User.Role.STAFF):
            self.client.force_login(User.objects.create_user(f"{role}@example.com", PASSWORD, role=role))
            self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_valid_submission_saves_everything(self):
        response = self.client.post(self.url, self.data(photos=[make_image("a.jpg"), make_image("b.png", "PNG")]))
        complaint = Complaint.objects.get()
        self.assertRedirects(response, reverse("complaints:my_detail", args=[complaint.reference_number]))
        self.assertEqual(complaint.reporter, self.citizen)
        self.assertEqual(complaint.status, Complaint.Status.SUBMITTED)
        self.assertEqual(complaint.location.address, "Narayangadh Chowk")
        self.assertEqual(str(complaint.location.latitude), "27.676600")
        images = list(complaint.images.all())
        self.assertEqual(len(images), 2)
        self.assertTrue(all(i.image_type == ComplaintImage.ImageType.INITIAL for i in images))
        # Files get random names, not the uploaded names.
        self.assertNotIn("a.jpg", {i.image.name.rsplit("/", 1)[-1] for i in images})
        history = complaint.history.get()
        self.assertEqual((history.old_status, history.new_status), ("", Complaint.Status.SUBMITTED))

    def test_photo_is_required(self):
        response = self.client.post(self.url, self.data(photos=[]))
        self.assertIn("photos", response.context["form"].errors)
        self.assertFalse(Complaint.objects.exists())

    def test_too_many_photos(self):
        response = self.client.post(self.url, self.data(photos=[make_image(f"{i}.jpg") for i in range(4)]))
        self.assertIn("at most 3", str(response.context["form"].errors["photos"]))

    def test_non_image_file_rejected(self):
        fake = SimpleUploadedFile("virus.jpg", b"this is not an image", content_type="image/jpeg")
        response = self.client.post(self.url, self.data(photos=[fake]))
        self.assertIn("photos", response.context["form"].errors)
        self.assertFalse(Complaint.objects.exists())

    def test_unsupported_image_format_rejected(self):
        response = self.client.post(self.url, self.data(photos=[make_image("anim.gif", "GIF")]))
        self.assertIn("not a JPEG, PNG or WebP", str(response.context["form"].errors["photos"]))

    def test_oversized_photo_rejected(self):
        big_bytes = SimpleUploadedFile("big.jpg", b"\xff" * (5 * 1024 * 1024 + 1), content_type="image/jpeg")
        response = self.client.post(self.url, self.data(photos=[big_bytes]))
        self.assertIn("larger than 5 MB", str(response.context["form"].errors["photos"]))

    def test_location_required_and_inside_nepal(self):
        response = self.client.post(self.url, self.data(latitude="", longitude=""))
        self.assertIn("latitude", response.context["form"].errors)
        response = self.client.post(self.url, self.data(latitude="51.5", longitude="-0.12"))
        self.assertIn("outside Nepal", str(response.context["form"].non_field_errors()))
        self.assertFalse(Complaint.objects.exists())

    def test_missing_fields(self):
        response = self.client.post(self.url, self.data(title="", category="", address=""))
        errors = response.context["form"].errors
        for field in ("title", "category", "address"):
            self.assertIn(field, errors)


class MyComplaintsTests(TestCase):
    def setUp(self):
        self.citizen = User.objects.create_user("c@example.com", PASSWORD)
        self.other = User.objects.create_user("o@example.com", PASSWORD)
        self.mine = make_complaint(self.citizen, title="My pothole")
        Location.objects.create(complaint=self.mine, address="Chaubiskothi", latitude="27.68", longitude="84.43")
        StatusHistory.objects.create(complaint=self.mine, new_status="submitted", changed_by=self.citizen, remarks="Complaint submitted by the citizen.")
        StatusHistory.objects.create(complaint=self.mine, old_status="submitted", new_status="under_review", remarks="Being checked.")
        self.theirs = make_complaint(self.other, title="Their drain")
        self.client.force_login(self.citizen)

    def test_list_shows_only_own(self):
        response = self.client.get(reverse("complaints:my_list"))
        self.assertContains(response, "My pothole")
        self.assertNotContains(response, "Their drain")

    def test_list_status_filter(self):
        response = self.client.get(reverse("complaints:my_list"), {"status": "resolved"})
        self.assertContains(response, "No complaints with this status")

    def test_detail_shows_timeline_and_map(self):
        response = self.client.get(reverse("complaints:my_detail", args=[self.mine.reference_number]))
        self.assertContains(response, "My pothole")
        self.assertContains(response, "Tracking timeline")
        self.assertContains(response, "Being checked.")
        self.assertContains(response, 'data-lat="27.680000"')
        history = list(response.context["history"])
        self.assertEqual([h.new_status for h in history], ["submitted", "under_review"])

    def test_cannot_open_other_citizens_complaint(self):
        response = self.client.get(reverse("complaints:my_detail", args=[self.theirs.reference_number]))
        self.assertEqual(response.status_code, 404)

    def test_staff_cannot_use_citizen_pages(self):
        self.client.force_login(User.objects.create_user("s@example.com", PASSWORD, role=User.Role.STAFF))
        self.assertEqual(self.client.get(reverse("complaints:my_list")).status_code, 403)
