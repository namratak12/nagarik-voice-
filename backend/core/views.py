from django.conf import settings
from django.db.models import Count, Q
from django.shortcuts import render
from django.utils.translation import gettext_lazy as _

from complaints.maps import map_points
from complaints.models import Complaint, ComplaintImage

S = Complaint.Status
ACTIVE_STATUSES = [S.UNDER_REVIEW, S.ASSIGNED, S.IN_PROGRESS, S.REOPENED]

# The stops on the home page "report journey", with the statuses counted at each stop.
JOURNEY = [
    ("submitted", _("Submitted"), _("You send a photo and pin the place."), [S.SUBMITTED]),
    ("review", _("Under review"), _("The municipality checks the report."), [S.UNDER_REVIEW, S.REOPENED]),
    ("assigned", _("Assigned"), _("It goes to the right department."), [S.ASSIGNED]),
    ("work", _("In progress"), _("Staff post updates from the site."), [S.IN_PROGRESS]),
    ("resolved", _("Resolved"), _("You see the after-repair photo and confirm."), [S.RESOLVED]),
]
HOME_MAP_LIMIT = 100

CATEGORY_EXAMPLES = {
    Complaint.Category.ROADS: _("Potholes, damaged roads, broken footpaths"),
    Complaint.Category.ELECTRICITY: _("Broken streetlights, damaged public poles"),
    Complaint.Category.DRAINAGE: _("Blocked drains, overflowing sewage, public waste"),
    Complaint.Category.WATER: _("Leaking pipes, damaged public taps"),
    Complaint.Category.FACILITIES: _("Damaged parks, benches and playgrounds"),
    Complaint.Category.OTHER: _("Fallen poles and other public infrastructure"),
}


# Photos in static/img/photos/, from Wikimedia Commons (resized and cropped). Shown on the About page.
PHOTO_CREDITS = [
    ("Narayangadh street, Bharatpur (home page)", "Krish Dulal", "CC BY-SA 3.0",
     "https://creativecommons.org/licenses/by-sa/3.0", "https://commons.wikimedia.org/wiki/File:Narayanghat.JPG"),
    ("Pothole", "Nalilanii", "CC BY 4.0",
     "https://creativecommons.org/licenses/by/4.0", "https://commons.wikimedia.org/wiki/File:Bache_grande_1.jpg"),
    ("Kathmandu-Bhaktapur Road at night", "Gaurav Dhwaj Khadka", "CC BY-SA 4.0",
     "https://creativecommons.org/licenses/by-sa/4.0", "https://commons.wikimedia.org/wiki/File:Kathmandu-Bhaktapur_Road.jpg"),
    ("Broken drain cover", "Avief.am", "CC BY 4.0",
     "https://creativecommons.org/licenses/by/4.0", "https://commons.wikimedia.org/wiki/File:Bache_en_la_calle.jpg"),
    ("Stone spout, Kathmandu", "Rajesh Dhungana", "CC BY-SA 4.0", "https://creativecommons.org/licenses/by-sa/4.0",
     "https://commons.wikimedia.org/wiki/File:Stone_Spout_Jada_Hanumandhoka_Durbar_Square_Kathmandu_Nepal_Rajesh_Dhungana_(8).jpg"),
    ("Narayanchaur park", "Shadow Ayush", "CC BY-SA 4.0",
     "https://creativecommons.org/licenses/by-sa/4.0", "https://commons.wikimedia.org/wiki/File:Narayanchaur_park.jpg"),
    ("Power pole, Kathmandu", "Wittylama", "CC BY-SA 4.0",
     "https://creativecommons.org/licenses/by-sa/4.0", "https://commons.wikimedia.org/wiki/File:Powerpole_Kathmandu.jpg"),
]


def home(request):
    public = Complaint.public()
    stats = public.aggregate(
        total=Count("id"),
        active=Count("id", filter=Q(status__in=ACTIVE_STATUSES)),
        resolved=Count("id", filter=Q(status=S.RESOLVED)),
    )
    counts = dict(public.values_list("category").annotate(n=Count("id")))
    categories = [
        {"value": value, "label": label, "examples": CATEGORY_EXAMPLES[value], "count": counts.get(value, 0),
         "photo": f"img/photos/{value}.jpg"}
        for value, label in Complaint.Category.choices
    ]
    status_counts = dict(public.values_list("status").annotate(n=Count("id")))
    journey = [
        {"key": key, "label": label, "text": text, "count": sum(status_counts.get(s, 0) for s in statuses)}
        for key, label, text, statuses in JOURNEY
    ]
    recent = Complaint.public_cards()[:3]
    points = map_points(public, HOME_MAP_LIMIT)
    return render(
        request,
        "core/home.html",
        {"stats": stats, "categories": categories, "recent": recent, "journey": journey,
         "points": points, "fixed": _latest_fixed(public)},
    )


def _latest_fixed(public):
    """The newest resolved complaint with an after-repair photo, for the "Recently fixed" panel."""
    resolution = ComplaintImage.ImageType.RESOLUTION
    fixed = (
        public.filter(status=S.RESOLVED, images__image_type=resolution)
        .select_related("location", "department").order_by("-updated_at").distinct().first()
    )
    if fixed:
        fixed.after_photo = fixed.images.filter(image_type=resolution).last()
        fixed.fix_note = (
            fixed.history.filter(new_status=S.RESOLVED).order_by("-created_at").values_list("remarks", flat=True).first()
        )
        fixed.citizen_feedback = fixed.feedback.filter(is_resolved=True).first()
    return fixed


def about(request):
    credits = [dict(zip(("subject", "author", "license", "license_url", "source"), c)) for c in PHOTO_CREDITS]
    return render(request, "core/about.html", {"photo_credits": credits})


def how_it_works(request):
    return render(request, "core/how_it_works.html")


def contact(request):
    return render(request, "core/contact.html", {"contact_email": settings.CONTACT_EMAIL})
