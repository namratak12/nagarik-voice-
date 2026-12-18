"""Create demo accounts and departments for trying the website locally.

    python manage.py seed_demo

Safe to run again: existing demo accounts are kept, and their password is reset.
Refuses to run when DEBUG is off, so demo passwords never reach a live website.
"""

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.test import override_settings

from complaints import workflow
from complaints.models import Complaint, ComplaintImage, Location, StatusHistory
from departments.models import Department, Municipality

DEMO_PASSWORD = "Demo@12345"
# title, category, description, address, ward, latitude, longitude, what happens to it
DEMO_COMPLAINTS = [
    ("Deep pothole near Narayangadh Chowk", "roads",
     "A deep pothole in the middle of the road. Motorbikes swerve to avoid it.",
     "Narayangadh Chowk", 4, "27.695000", "84.424500", "in_progress"),
    ("Streetlights not working on Hospital Road", "electricity",
     "Five streetlights in a row have been dark for two weeks. The road is unsafe at night.",
     "Bharatpur Hospital Road", 10, "27.683700", "84.430000", "submitted"),
    ("Broken drain cover at Pulchowk", "drainage",
     "The metal drain cover is broken and the opening is dangerous for people walking.",
     "Pulchowk", 3, "27.688500", "84.433500", "under_review"),
    ("Public tap leaking at Shantichowk", "water",
     "Water has been leaking from the public tap for days and the area is muddy.",
     "Shantichowk", 5, "27.679000", "84.440000", "assigned"),
    ("Broken footpath tiles in the park", "facilities",
     "Several footpath tiles are broken and people trip over them.",
     "Near the city park", 7, "27.674000", "84.429000", "resolved"),
    ("Tangled electric wires hanging low", "other",
     "Electric and cable wires hang low over the street near the shops.",
     "Bharatpur Bazaar", 2, "27.670000", "84.445000", "submitted"),
]

DEPARTMENTS = ["Roads Department", "Electricity Department", "Drainage Department", "Water Supply Department"]


class Command(BaseCommand):
    help = "Create demo administrator, staff and citizen accounts (development only)."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("seed_demo only runs when DEBUG=True (never on the live website).")

        User = get_user_model()
        municipality = Municipality.objects.get(name="Bharatpur Metropolitan City")
        departments = {
            name: Department.objects.get_or_create(municipality=municipality, name=name)[0] for name in DEPARTMENTS
        }

        accounts = [
            ("admin@demo.np", "Demo", "Admin", User.Role.ADMIN, None),
            ("roads.staff@demo.np", "Ram", "Roads Staff", User.Role.STAFF, departments["Roads Department"]),
            ("citizen@demo.np", "Sita", "Citizen", User.Role.CITIZEN, None),
        ]
        for email, first, last, role, department in accounts:
            user, _ = User.objects.get_or_create(email=email)
            user.first_name, user.last_name, user.role, user.department = first, last, role, department
            # The demo administrator can also open Django's built-in /admin/ site.
            user.is_staff = user.is_superuser = role == User.Role.ADMIN
            user.set_password(DEMO_PASSWORD)
            user.save()

        created = self.create_complaints(User, departments)

        self.stdout.write(self.style.SUCCESS(f"Demo data ready ({created} new demo complaints). Log in at /accounts/login/ with:"))
        for email, _, _, role, _ in accounts:
            self.stdout.write(f"  {role.label:<18} {email:<22} password: {DEMO_PASSWORD}")

    @staticmethod
    def photo(category):
        """One of the credited website photos, used as the demo complaint's photo."""
        path = settings.FRONTEND_DIR / "static" / "img" / "photos" / f"{category}.jpg"
        return ContentFile(path.read_bytes(), name=f"{category}.jpg")

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")  # no demo emails
    @transaction.atomic
    def create_complaints(self, User, departments):
        citizen = User.objects.get(email="citizen@demo.np")
        if citizen.complaints.exists():
            return 0  # already seeded
        admin = User.objects.get(email="admin@demo.np")
        staff = User.objects.get(email="roads.staff@demo.np")
        S = Complaint.Status
        for title, category, description, address, ward, lat, lng, outcome in DEMO_COMPLAINTS:
            complaint = Complaint.objects.create(reporter=citizen, title=title, description=description, category=category)
            Location.objects.create(complaint=complaint, address=address, ward_number=ward, latitude=lat, longitude=lng)
            ComplaintImage.objects.create(complaint=complaint, image=self.photo(category), uploaded_by=citizen)
            StatusHistory.objects.create(complaint=complaint, new_status=S.SUBMITTED, changed_by=citizen,
                                         remarks="Complaint submitted by the citizen.")
            if outcome == S.SUBMITTED:
                continue
            workflow.change_status(complaint, S.UNDER_REVIEW, admin)
            if outcome == S.UNDER_REVIEW:
                continue
            if outcome == S.ASSIGNED:
                workflow.assign(complaint, departments["Water Supply Department"], None, admin)
                continue
            complaint.priority = Complaint.Priority.HIGH
            complaint.save(update_fields=["priority"])
            workflow.assign(complaint, departments["Roads Department"], staff, admin)
            workflow.start_work(complaint, staff)
            workflow.add_progress(complaint, staff, "Site inspected. Materials ordered.")
            if outcome == S.RESOLVED:
                workflow.resolve(complaint, staff, "Broken tiles replaced and the path levelled.", [self.photo(category)])
                workflow.give_feedback(complaint, citizen, True, 5, "Fixed quickly, thank you.")
        return len(DEMO_COMPLAINTS)
