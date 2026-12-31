from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def test_oidc_handoff_route_requires_same_origin_and_verifies_token():
    source = (ROOT / "app/api/rani/auth/oidc/complete/route.ts").read_text()
    assert "hasSameOrigin(request)" in source
    assert 'Authorization: `Bearer ${token}`' in source
    assert 'httpOnly: true' in source
    assert 'sameSite: "lax"' in source

def test_oidc_handoff_does_not_accept_token_from_url():
    source = (ROOT / "app/api/rani/auth/oidc/complete/route.ts").read_text()
    assert 'request.formData()' not in source
    assert 'request.body?.getReader()' in source
    assert 'total > 8192' in source
    assert 'searchParams' not in source

def test_login_only_exposes_start_link_when_public_api_is_configured():
    source = (ROOT / "app/login/page.tsx").read_text()
    assert "RANI_API_PUBLIC_URL" in source
    assert "/v1/auth/oidc/start" in source


def test_oidc_handoff_restricts_body_type_and_bounds_stream_size():
    source = (ROOT / "app/api/rani/auth/oidc/complete/route.ts").read_text()
    assert 'application/x-www-form-urlencoded' in source
    assert 'status: 415' in source
    assert 'status: 413' in source


def test_oidc_handoff_rejects_duplicate_or_unexpected_form_fields_and_invalid_utf8():
    source = (ROOT / "app/api/rani/auth/oidc/complete/route.ts").read_text()
    assert 'new TextDecoder("utf-8", { fatal: true })' in source
    assert 'params.getAll("session_token")' in source
    assert 'params.size !== 1 || tokens.length !== 1' in source
    assert 'Invalid sign-in handoff encoding' in source
