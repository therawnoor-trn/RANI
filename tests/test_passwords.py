import pytest
from app.services.passwords import hash_password, verify_password


def test_password_hash_is_salted_and_verifies():
    first = hash_password("correct horse battery staple")
    second = hash_password("correct horse battery staple")
    assert first != second
    assert verify_password("correct horse battery staple", first)
    assert not verify_password("wrong password", first)


def test_password_policy_rejects_short_passwords():
    with pytest.raises(ValueError):
        hash_password("short")


def test_malformed_hash_fails_closed():
    assert not verify_password("anything long enough", "not-a-hash")
