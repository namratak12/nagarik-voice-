"""Turns complaints into map markers. Used by the home page, the public issue map and the admin map."""

from django.urls import reverse


def map_points(complaints, limit, detail_url=None):
    """One marker per complaint that has a location. Only public, non-personal fields are included.

    detail_url: a URL name such as "manage:detail"; when given, each popup links to the complaint.
    """
    located = complaints.select_related("location").prefetch_related(None).filter(location__latitude__isnull=False)
    points = []
    for c in located[:limit]:
        point = {
            "ref": c.reference_number, "title": c.title, "category": c.get_category_display(),
            "status": c.status, "status_label": c.get_status_display(),
            "place": str(c.location),
            "lat": float(c.location.latitude), "lng": float(c.location.longitude),
            "date": c.created_at.strftime("%d %b %Y"),
        }
        if detail_url:
            point["url"] = reverse(detail_url, args=[c.reference_number])
        points.append(point)
    return points
