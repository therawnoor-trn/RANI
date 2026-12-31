import base64, hashlib, hmac, json, time
from fastapi import HTTPException
from app.core.config import settings


def issue_state(workspace_id: str, actor_id: str) -> str:
    payload = json.dumps({"w": workspace_id, "a": actor_id, "t": int(time.time())}, separators=(",", ":")).encode()
    body = base64.urlsafe_b64encode(payload).decode().rstrip("=")
    sig = hmac.new(settings.app_secret.encode(), body.encode(), hashlib.sha256).hexdigest()
    return f"{body}.{sig}"


def read_state(state: str) -> tuple[str, str]:
    try:
        body, signature = state.split(".", 1)
        expected = hmac.new(settings.app_secret.encode(), body.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature, expected):
            raise ValueError("signature")
        payload = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        if int(time.time()) - int(payload["t"]) > 600:
            raise ValueError("expired")
        return str(payload["w"]), str(payload["a"])
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Invalid or expired OAuth state") from exc
