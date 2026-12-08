from django.apps import AppConfig


class SetlistsConfig(AppConfig):
    name = 'setlists'

    def ready(self):
        from . import signals  # noqa: F401
