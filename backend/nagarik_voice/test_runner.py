from django.conf import settings
from django.test.runner import DiscoverRunner


class BackendTestRunner(DiscoverRunner):
    """Runs the tests found in the backend folder when no test names are given."""

    def build_suite(self, test_labels=None, **kwargs):
        return super().build_suite(test_labels or [str(settings.BACKEND_DIR)], **kwargs)
