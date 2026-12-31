"""Provider-neutral OIDC primitives. Provider metadata is discovered from the configured issuer."""
import base64
import hashlib
import secrets
from urllib.parse import urlencode
import httpx
import jwt
from jwt import PyJWKClient
from fastapi import HTTPException
from app.core.config import settings


def _configured():
    if not (settings.oidc_issuer and settings.oidc_client_id and settings.oidc_client_secret):
        raise HTTPException(status_code=503, detail="RANI sign-in provider is not configured")


def random_token(nbytes: int = 32) -> str:
    return secrets.token_urlsafe(nbytes)


def state_digest(state: str) -> str:
    return hashlib.sha256(state.encode()).hexdigest()


def pkce_challenge(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode()).digest()
    return base64.urlsafe_b64encode(digest).decode().rstrip("=")


def discover() -> dict:
    _configured()
    issuer = settings.oidc_issuer.rstrip("/")
    try:
        response = httpx.get(issuer + "/.well-known/openid-configuration", timeout=8.0, follow_redirects=False)
        response.raise_for_status()
        metadata = response.json()
        if metadata.get("issuer", "").rstrip("/") != issuer:
            raise ValueError("discovery issuer mismatch")
        for key in ("authorization_endpoint", "token_endpoint", "jwks_uri"):
            if not str(metadata.get(key, "")).startswith("https://"):
                raise ValueError("OIDC metadata endpoint must use HTTPS")
        if "openid" not in metadata.get("scopes_supported", ["openid"]):
            raise ValueError("provider does not advertise OpenID Connect")
        return metadata
    except Exception as exc:
        raise HTTPException(status_code=502, detail="Unable to validate OIDC provider discovery") from exc


def authorization_url(metadata: dict, state: str, nonce: str, verifier: str) -> str:
    params = {
        "client_id": settings.oidc_client_id,
        "redirect_uri": settings.oidc_redirect_uri,
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "nonce": nonce,
        "code_challenge": pkce_challenge(verifier),
        "code_challenge_method": "S256",
    }
    return metadata["authorization_endpoint"] + "?" + urlencode(params)


def exchange_and_verify(metadata: dict, code: str, verifier: str, nonce: str) -> dict:
    try:
        response = httpx.post(metadata["token_endpoint"], data={
            "grant_type": "authorization_code", "code": code,
            "redirect_uri": settings.oidc_redirect_uri,
            "client_id": settings.oidc_client_id,
            "client_secret": settings.oidc_client_secret,
            "code_verifier": verifier,
        }, timeout=10.0, follow_redirects=False)
        response.raise_for_status()
        id_token = response.json()["id_token"]
        signing_key = PyJWKClient(metadata["jwks_uri"], timeout=8).get_signing_key_from_jwt(id_token).key
        claims = jwt.decode(id_token, signing_key, algorithms=["RS256", "ES256"],
            audience=settings.oidc_client_id, issuer=metadata["issuer"],
            options={"require": ["exp", "iat", "sub", "iss", "aud"]})
        # OIDC Core requires azp validation when the audience has multiple
        # values; when azp is present for any audience shape, it must still
        # identify this client. Do not silently accept a conflicting claim.
        authorized_party = claims.get("azp")
        if authorized_party is not None and authorized_party != settings.oidc_client_id:
            raise ValueError("authorized party mismatch")
        if isinstance(claims.get("aud"), list) and len(claims["aud"]) > 1 and authorized_party != settings.oidc_client_id:
            raise ValueError("authorized party required for multiple audiences")
        if not secrets.compare_digest(str(claims.get("nonce", "")), nonce):
            raise ValueError("nonce mismatch")
        subject = claims.get("sub")
        email = claims.get("email")
        if not isinstance(subject, str) or not subject.strip() or len(subject) > 255:
            raise ValueError("valid subject required")
        if (claims.get("email_verified") is not True or not isinstance(email, str)
                or not email.strip() or len(email.strip()) > 320):
            raise ValueError("verified email required")
        if not isinstance(metadata.get("issuer"), str) or not metadata["issuer"].strip() or len(metadata["issuer"]) > 512:
            raise ValueError("valid issuer required")
        return claims
    except Exception as exc:
        raise HTTPException(status_code=401, detail="OIDC identity verification failed") from exc
