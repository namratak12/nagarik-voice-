from django.apps import AppConfig
from django.contrib.staticfiles.apps import StaticFilesConfig as BaseStaticFilesConfig


class CoreConfig(AppConfig):
    name = 'core'


class StaticFilesConfig(BaseStaticFilesConfig):
    """Like Django's staticfiles app, but skips the Tailwind source (static/src/)."""

    ignore_patterns = [*BaseStaticFilesConfig.ignore_patterns, "src/*"]
