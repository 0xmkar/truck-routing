"""HERE API key. Read from the environment when a call runs."""

import os

from integrations.http import VendorError


def api_key() -> str:
    key = os.environ.get("HERE_API_KEY", "").strip()
    if not key:
        raise VendorError("HERE_API_KEY is not set")
    return key
