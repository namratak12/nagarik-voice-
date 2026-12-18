"""Find reports that may describe the same problem (same category, nearby, around the same time)."""

import math
from datetime import timedelta
from decimal import Decimal

from .models import Complaint

RADIUS_M = 150
WINDOW_DAYS = 30


def distance_m(lat1, lng1, lat2, lng2):
    """Distance between two points in metres (haversine formula)."""
    lat1, lng1, lat2, lng2 = map(lambda v: math.radians(float(v)), (lat1, lng1, lat2, lng2))
    a = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2
    return 6_371_000 * 2 * math.asin(math.sqrt(a))


def possible_duplicates(complaint, limit=5):
    location = getattr(complaint, "location", None)
    if location is None or location.latitude is None:
        return []
    lat, lng = Decimal(str(location.latitude)), Decimal(str(location.longitude))
    # A quick box around the point first, then the exact distance.
    d_lat = Decimal(RADIUS_M / 111_000)
    d_lng = Decimal(RADIUS_M / (111_000 * max(math.cos(math.radians(float(lat))), 0.01)))
    window = timedelta(days=WINDOW_DAYS)
    candidates = (
        Complaint.objects.exclude(pk=complaint.pk)
        .exclude(status=Complaint.Status.REJECTED)
        .filter(
            category=complaint.category,
            created_at__range=(complaint.created_at - window, complaint.created_at + window),
            location__latitude__range=(lat - d_lat, lat + d_lat),
            location__longitude__range=(lng - d_lng, lng + d_lng),
        )
        .select_related("location")
    )
    results = []
    for other in candidates:
        meters = distance_m(lat, lng, other.location.latitude, other.location.longitude)
        if meters <= RADIUS_M:
            other.distance_m = round(meters)
            results.append(other)
    return sorted(results, key=lambda c: c.distance_m)[:limit]
