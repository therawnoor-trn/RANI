"""Small, explicit HTTP adapters. No provider call is made until a user connects an account."""
import base64
from email.message import EmailMessage
import httpx
from app.core.config import settings

GOOGLE_TOKEN = "https://oauth2.googleapis.com/token"
GMAIL_API = "https://gmail.googleapis.com/gmail/v1"
TELEGRAM_API = "https://api.telegram.org"
GRAPH_API = f"https://graph.facebook.com/{settings.meta_graph_version}"

async def google_exchange_code(code: str) -> dict:
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.post(GOOGLE_TOKEN, data={"code": code, "client_id": __import__('app.core.config', fromlist=['settings']).settings.google_client_id,
            "client_secret": __import__('app.core.config', fromlist=['settings']).settings.google_client_secret,
            "redirect_uri": __import__('app.core.config', fromlist=['settings']).settings.google_redirect_uri,
            "grant_type": "authorization_code"})
        response.raise_for_status()
        return response.json()

async def google_refresh(refresh_token: str) -> dict:
    from app.core.config import settings
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.post(GOOGLE_TOKEN, data={"refresh_token": refresh_token,
            "client_id": settings.google_client_id, "client_secret": settings.google_client_secret,
            "grant_type": "refresh_token"})
        response.raise_for_status(); return response.json()

async def google_profile(access_token: str) -> dict:
    async with httpx.AsyncClient(timeout=20) as client:
        r = await client.get(f"{GMAIL_API}/users/me/profile", headers={"Authorization": f"Bearer {access_token}"})
        r.raise_for_status(); return r.json()

async def gmail_list_messages(access_token: str, query: str = "", limit: int = 20) -> dict:
    async with httpx.AsyncClient(timeout=20) as client:
        r = await client.get(f"{GMAIL_API}/users/me/messages", headers={"Authorization": f"Bearer {access_token}"}, params={"q": query, "maxResults": min(max(limit, 1), 100)})
        r.raise_for_status(); return r.json()

async def gmail_create_draft(access_token: str, to: str, subject: str, body: str) -> dict:
    msg = EmailMessage(); msg["To"] = to; msg["Subject"] = subject; msg.set_content(body)
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode().rstrip("=")
    async with httpx.AsyncClient(timeout=20) as client:
        r = await client.post(f"{GMAIL_API}/users/me/drafts", headers={"Authorization": f"Bearer {access_token}"}, json={"message":{"raw":raw}})
        r.raise_for_status(); return r.json()

async def gmail_send(access_token: str, to: str, subject: str, body: str, *,
                     thread_id: str | None = None, in_reply_to: str | None = None,
                     references: str | None = None, attachments: list[dict] | None = None) -> dict:
    """Send a new email or a correctly linked reply in an existing Gmail thread."""
    msg = EmailMessage(); msg["To"] = to; msg["Subject"] = subject
    if thread_id:
        if not in_reply_to or not in_reply_to.strip():
            raise ValueError("Threaded Gmail replies require the original RFC Message-ID")
        msg["In-Reply-To"] = in_reply_to
        reference_parts = (references or "").split()
        if in_reply_to not in reference_parts:
            reference_parts.append(in_reply_to)
        msg["References"] = " ".join(reference_parts)
    msg.set_content(body)
    for attachment in attachments or []:
        try:
            data = base64.b64decode(attachment["data_base64"], validate=True)
            maintype, subtype = attachment["mime_type"].split("/", 1)
            msg.add_attachment(data, maintype=maintype, subtype=subtype, filename=attachment["filename"])
        except Exception as exc:
            raise ValueError("Invalid Gmail attachment payload") from exc
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode().rstrip("=")
    request_body = {"raw": raw}
    if thread_id:
        request_body["threadId"] = thread_id
    async with httpx.AsyncClient(timeout=20) as client:
        r = await client.post(f"{GMAIL_API}/users/me/messages/send", headers={"Authorization": f"Bearer {access_token}"}, json=request_body)
        r.raise_for_status(); return r.json()

async def telegram_get_me(token: str) -> dict:
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.get(f"{TELEGRAM_API}/bot{token}/getMe"); r.raise_for_status(); data = r.json()
        if not data.get("ok"): raise ValueError("Telegram rejected bot token")
        return data["result"]

async def telegram_send(token: str, chat_id: str, text: str) -> dict:
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.post(f"{TELEGRAM_API}/bot{token}/sendMessage", json={"chat_id": chat_id, "text": text})
        r.raise_for_status(); data = r.json()
        if not data.get("ok"): raise ValueError(data.get("description", "Telegram send failed"))
        return data["result"]

async def whatsapp_verify(phone_number_id: str, access_token: str) -> dict:
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.get(f"{GRAPH_API}/{phone_number_id}", headers={"Authorization": f"Bearer {access_token}"}, params={"fields": "id,display_phone_number,verified_name"})
        r.raise_for_status(); return r.json()

async def whatsapp_send(phone_number_id: str, access_token: str, to: str, text: str) -> dict:
    async with httpx.AsyncClient(timeout=20) as client:
        r = await client.post(f"{GRAPH_API}/{phone_number_id}/messages", headers={"Authorization": f"Bearer {access_token}"}, json={"messaging_product":"whatsapp","recipient_type":"individual","to":to,"type":"text","text":{"preview_url":False,"body":text}})
        r.raise_for_status(); return r.json()


async def telegram_set_webhook(token: str, url: str, secret_token: str) -> None:
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.post(f"{TELEGRAM_API}/bot{token}/setWebhook", json={"url":url, "secret_token":secret_token, "allowed_updates":["message", "edited_message", "callback_query"]})
        r.raise_for_status(); data = r.json()
        if not data.get("ok"): raise ValueError(data.get("description", "Telegram webhook registration failed"))


async def gmail_get_message(access_token: str, message_id: str) -> dict:
    """Fetch one complete Gmail message; callers must keep the result workspace-scoped."""
    async with httpx.AsyncClient(timeout=25) as client:
        r = await client.get(f"{GMAIL_API}/users/me/messages/{message_id}",
            headers={"Authorization": f"Bearer {access_token}"}, params={"format": "full"})
        r.raise_for_status(); return r.json()


async def gmail_list_history(access_token: str, start_history_id: str, limit: int = 100) -> dict:
    async with httpx.AsyncClient(timeout=25) as client:
        r = await client.get(f"{GMAIL_API}/users/me/history",
            headers={"Authorization": f"Bearer {access_token}"},
            params={"startHistoryId": start_history_id, "historyTypes": "messageAdded",
                    "maxResults": min(max(limit, 1), 500)})
        r.raise_for_status(); return r.json()


async def meta_exchange_code(code: str) -> dict:
    from app.core.config import settings
    async with httpx.AsyncClient(timeout=25) as client:
        r = await client.get(f"https://graph.facebook.com/{settings.meta_graph_version}/oauth/access_token", params={
            "client_id": settings.meta_app_id, "client_secret": settings.meta_app_secret,
            "redirect_uri": settings.meta_oauth_redirect_uri, "code": code})
        r.raise_for_status(); short = r.json()
        r = await client.get(f"https://graph.facebook.com/{settings.meta_graph_version}/oauth/access_token", params={
            "grant_type":"fb_exchange_token", "client_id":settings.meta_app_id,
            "client_secret":settings.meta_app_secret, "fb_exchange_token":short["access_token"]})
        r.raise_for_status(); return r.json()

async def meta_list_pages(user_access_token: str) -> list[dict]:
    async with httpx.AsyncClient(timeout=25) as client:
        r = await client.get(f"https://graph.facebook.com/{settings.meta_graph_version}/me/accounts",
            headers={"Authorization":f"Bearer {user_access_token}"},
            params={"fields":"id,name,access_token,instagram_business_account{id,username,name}"})
        r.raise_for_status(); return r.json().get("data", [])


async def meta_verify_page(page_id: str, page_access_token: str) -> dict:
    """Verify a stored Meta Page token against the Graph API without changing data."""
    if not page_id or not page_access_token:
        raise ValueError("Meta page verification requires page ID and access token")
    async with httpx.AsyncClient(timeout=15) as client:
        response = await client.get(
            f"{GRAPH_API}/{page_id}",
            headers={"Authorization": f"Bearer {page_access_token}"},
            params={"fields": "id,name"},
        )
        response.raise_for_status()
        return response.json()


async def meta_send_message(page_id: str, page_access_token: str, recipient_id: str, text: str) -> dict:
    """Send a policy-scoped text response through Messenger Platform.

    Used for Facebook Page Messenger and Instagram accounts connected through
    a linked Facebook Page. The caller enforces the 24-hour response window.
    """
    if not all(isinstance(value, str) and value.strip() for value in (page_id, page_access_token, recipient_id, text)):
        raise ValueError("Meta send requires page, token, recipient and message text")
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.post(
            f"{GRAPH_API}/{page_id}/messages",
            headers={"Authorization": f"Bearer {page_access_token}"},
            json={"recipient": {"id": recipient_id}, "messaging_type": "RESPONSE", "message": {"text": text}},
        )
        response.raise_for_status()
        return response.json()
