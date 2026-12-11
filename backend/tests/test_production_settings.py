import importlib
import sys

import pytest
from django.core.exceptions import ImproperlyConfigured


def test_production_settings_reject_insecure_defaults(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "django-insecure-local-only")
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("ALLOWED_HOSTS", "")
    sys.modules.pop("config.settings.production", None)

    with pytest.raises(ImproperlyConfigured):
        importlib.import_module("config.settings.production")
