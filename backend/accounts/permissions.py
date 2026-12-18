"""
Role-based access control.

Use `@role_required(User.Role.ADMIN)` on a function view, or `RoleRequiredMixin`
with `allowed_roles = [...]` on a class-based view. Visitors who are not logged
in are sent to the login page; logged-in users with the wrong role get a
403 "Access denied" page.
"""

from functools import wraps

from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied


def role_required(*roles):
    def decorator(view_func):
        @wraps(view_func)
        def check_role(request, *args, **kwargs):
            if request.user.role not in roles:
                raise PermissionDenied
            return view_func(request, *args, **kwargs)

        # login_required runs first, so check_role always has a logged-in user.
        return login_required(check_role)

    return decorator


class RoleRequiredMixin(LoginRequiredMixin):
    allowed_roles = ()

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if request.user.role not in self.allowed_roles:
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)
