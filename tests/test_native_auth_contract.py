from app.api.routes.native_auth import _email
from fastapi import HTTPException
import pytest


def test_email_is_normalized():
    assert _email("  PERSON@Example.com ") == "person@example.com"


def test_email_rejects_invalid_values():
    with pytest.raises(HTTPException):
        _email("not-an-email")
