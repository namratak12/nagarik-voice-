def unread_notifications(request):
    """Adds the unread count used by the bell icon in the header."""
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return {}
    return {"unread_notifications": user.notifications.filter(is_read=False).count()}
