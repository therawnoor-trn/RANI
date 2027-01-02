from datetime import datetime, timezone
import hashlib, hmac, json, secrets
from uuid import uuid4
from urllib.parse import urlencode
from fastapi import APIRouter, Depends, Header, HTTPException, Query
from fastapi.responses import RedirectResponse, PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy import select, or_, cast, String
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.security import require_api_key, require_actor_id
from app.core.workspaces import require_workspace_membership
from app.db.session import get_db
from app.models.connected_account import ConnectedAccount
from app.models.audit import AuditEvent, InboundEvent
from app.services.secret_store import encrypt_secret, decrypt_secret
from app.connectors import providers
from app.models.conversation import Conversation, Message
from app.models.oauth_transaction import ProviderOAuthTransaction
from app.models.worker_heartbeat import WorkerHeartbeat
from app.services.conversation_ingest import normalize_event, normalize_gmail_message, process_pending_events
from app.services.notifications import notify_workspace

router = APIRouter(prefix="/v1/connections", dependencies=[Depends(require_api_key)])
# OAuth providers redirect browsers directly; signed one-time state is the callback authenticator.
public_router = APIRouter(prefix="/v1/connections")

class TelegramConnect(BaseModel):
    workspace_id: str
    bot_token: str = Field(min_length=20, max_length=256)
    label: str | None = None

class WhatsAppConnect(BaseModel):
    workspace_id: str
    phone_number_id: str = Field(min_length=3, max_length=64)
    access_token: str = Field(min_length=20, max_length=4096)
    label: str | None = None

class GmailSend(BaseModel):
    to: str = Field(min_length=3, max_length=320)
    subject: str = Field(max_length=998)
    body: str = Field(min_length=1, max_length=100000)

class TelegramSend(BaseModel):
    chat_id: str
    text: str = Field(min_length=1, max_length=4096)

class WhatsAppSend(BaseModel):
    to: str
    text: str = Field(min_length=1, max_length=4096)


def _audit(db: Session, workspace_id: str, actor_id: str, event: str, target_id: str, details: dict | None = None):
    db.add(AuditEvent(id=str(uuid4()), workspace_id=workspace_id, actor_user_id=actor_id,
        event_type=event, target_type="connected_account", target_id=target_id, details=details or {}))


async def send_meta_conversation_reply(db: Session, account: ConnectedAccount, conversation_id: str, text: str) -> dict:
    """Send a reply only to a known conversation with a recent inbound message."""
    conversation = db.scalar(select(Conversation).where(
        Conversation.id == conversation_id, Conversation.workspace_id == account.workspace_id,
        Conversation.connected_account_id == account.id, Conversation.provider == account.provider))
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found for this connected account")
    latest_inbound = db.scalar(select(Message).where(
        Message.conversation_id == conversation.id, Message.workspace_id == account.workspace_id,
        Message.direction == "inbound").order_by(Message.provider_timestamp.desc()).limit(1))
    if latest_inbound is None:
        raise HTTPException(status_code=409, detail="A recipient-initiated message is required before replying")
    inbound_at = latest_inbound.provider_timestamp
    if inbound_at.tzinfo is None:
        inbound_at = inbound_at.replace(tzinfo=timezone.utc)
    if (datetime.now(timezone.utc) - inbound_at).total_seconds() > 24 * 60 * 60:
        raise HTTPException(status_code=409, detail="Meta's standard 24-hour messaging window has expired")
    credentials = json.loads(decrypt_secret(account.credentials_ciphertext))
    page_id = str((account.provider_metadata or {}).get("page_id") or account.provider_account_id)
    access_token = credentials.get("access_token")
    try:
        result = await providers.meta_send_message(page_id, access_token, conversation.participant_id, text)
    except Exception as exc:
        raise HTTPException(status_code=502, detail="Meta message send failed; provider result may be uncertain") from exc
    message_id = str(result.get("message_id") or "")
    if not message_id:
        raise HTTPException(status_code=502, detail="Meta accepted no verifiable message ID; delivery status is uncertain")
    now = datetime.now(timezone.utc)
    db.add(Message(id=str(uuid4()), workspace_id=account.workspace_id, conversation_id=conversation.id,
        connected_account_id=account.id, provider=account.provider, provider_message_id=message_id,
        direction="outbound", sender_id=account.provider_account_id, sender_name=account.display_label,
        body=text, content_type="text", provider_timestamp=now, raw_metadata={"recipient_id": conversation.participant_id}))
    conversation.last_message_at = now
    conversation.last_message_preview = text[:500]
    return {"message_id": message_id, "recipient_id": result.get("recipient_id"), "provider": account.provider}


def _require_send_confirmation(membership, confirmed: bool):
    if membership.role not in {"owner", "admin"}:
        raise HTTPException(status_code=403, detail="Only workspace owners or admins can send through connected accounts")
    if not confirmed:
        raise HTTPException(status_code=428, detail="Explicit send confirmation required")

async def _gmail_tokens(account: ConnectedAccount, db: Session) -> dict:
    import json
    tokens = json.loads(decrypt_secret(account.credentials_ciphertext))
    if int(tokens.get("expires_at", 0)) < int(datetime.now(timezone.utc).timestamp()) + 60:
        refresh = tokens.get("refresh_token")
        if not refresh: raise HTTPException(status_code=409, detail="Gmail access expired; reconnect account")
        try: fresh = await providers.google_refresh(refresh)
        except Exception as exc: raise HTTPException(status_code=502, detail="Gmail token refresh failed; reconnect account") from exc
        tokens.update(fresh); tokens["refresh_token"] = refresh
        tokens["expires_at"] = int(datetime.now(timezone.utc).timestamp()) + int(fresh.get("expires_in", 3600))
        account.credentials_ciphertext = encrypt_secret(json.dumps(tokens)); db.commit()
    return tokens

def _account(db: Session, workspace_id: str, account_id: str, provider: str) -> ConnectedAccount:
    account = db.scalar(select(ConnectedAccount).where(ConnectedAccount.id == account_id,
        ConnectedAccount.workspace_id == workspace_id, ConnectedAccount.provider == provider,
        ConnectedAccount.status == "connected"))
    if account is None: raise HTTPException(status_code=404, detail="Connected account not found")
    if not account.credentials_ciphertext: raise HTTPException(status_code=409, detail="Connection has no stored credentials")
    return account


META_SCOPES = "pages_show_list,pages_read_engagement,pages_manage_metadata,pages_messaging,instagram_basic,instagram_manage_messages"

def _meta_state_hash(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()

@router.get("/meta/start")
def meta_oauth_start(workspace_id: str, provider: str = Query("facebook_messenger", pattern="^(facebook_messenger|instagram_messaging)$"),
                     x_actor_id: str = Depends(require_actor_id), db: Session = Depends(get_db)):
    require_workspace_membership(db, workspace_id, x_actor_id)
    if not settings.meta_app_id or not settings.meta_app_secret:
        raise HTTPException(status_code=503, detail="Meta app ID and secret are not configured")
    state = secrets.token_urlsafe(32)
    tx = ProviderOAuthTransaction(id=str(uuid4()), state_hash=_meta_state_hash(state), workspace_id=workspace_id,
        actor_id=x_actor_id, provider=provider, expires_at=datetime.now(timezone.utc).replace(microsecond=0) + __import__('datetime').timedelta(minutes=10))
    db.add(tx); db.commit()
    params = {"client_id":settings.meta_app_id, "redirect_uri":settings.meta_oauth_redirect_uri,
        "response_type":"code", "scope":META_SCOPES, "state":state, "auth_type":"rerequest"}
    return {"authorization_url":"https://www.facebook.com/" + settings.meta_graph_version + "/dialog/oauth?" + urlencode(params), "expires_in":600}

@public_router.get("/meta/callback")
async def meta_oauth_callback(code: str | None = None, state: str | None = None, error: str | None = None, db: Session = Depends(get_db)):
    if error or not code or not state:
        return RedirectResponse(url=f"{settings.web_base_url.rstrip('/')}/?connected=meta_error", status_code=303)
    tx = db.scalar(select(ProviderOAuthTransaction).where(ProviderOAuthTransaction.state_hash == _meta_state_hash(state), ProviderOAuthTransaction.provider.in_(["facebook_messenger", "instagram_messaging"])))
    if tx is None:
        raise HTTPException(status_code=400, detail="Invalid or already-used Meta OAuth state")
    # Consume before exchanging the code: callbacks are single-use, including failed exchanges.
    workspace_id, actor_id, expires_at = tx.workspace_id, tx.actor_id, tx.expires_at
    db.delete(tx); db.commit()
    if expires_at.replace(tzinfo=timezone.utc) < datetime.now(timezone.utc):
        raise HTTPException(status_code=400, detail="Meta OAuth state expired")
    require_workspace_membership(db, workspace_id, actor_id)
    try:
        tokens = await providers.meta_exchange_code(code)
        pages = await providers.meta_list_pages(tokens["access_token"])
    except Exception as exc:
        raise HTTPException(status_code=502, detail="Meta authorization or Page discovery failed; no accounts were saved") from exc
    if not pages:
        return RedirectResponse(url=f"{settings.web_base_url.rstrip('/')}/?connected=meta_no_pages", status_code=303)
    saved = {"facebook_messenger":0, "instagram_messaging":0}
    for page in pages:
        page_token = page.get("access_token")
        page_id = str(page.get("id") or "")
        if not page_token or not page_id: continue
        page_row = db.scalar(select(ConnectedAccount).where(ConnectedAccount.workspace_id==workspace_id, ConnectedAccount.provider=="facebook_messenger", ConnectedAccount.provider_account_id==page_id))
        created = page_row is None
        if not page_row: page_row=ConnectedAccount(id=str(uuid4()),workspace_id=workspace_id,provider="facebook_messenger",provider_account_id=page_id); db.add(page_row)
        page_row.credentials_ciphertext=encrypt_secret(json.dumps({"access_token":page_token,"expires_in":tokens.get("expires_in")}))
        page_row.display_label=page.get("name") or "Facebook Page"; page_row.status="connected"
        page_row.provider_metadata={"page_id":page_id,"source":"meta_oauth","instagram_account_id":(page.get("instagram_business_account") or {}).get("id")}
        _audit(db,workspace_id,actor_id,"connection.created" if created else "connection.refreshed",page_row.id,{"provider":"facebook_messenger"}); saved["facebook_messenger"]+=1
        ig=page.get("instagram_business_account") or {}
        if ig.get("id"):
            ig_id=str(ig["id"]); ig_row=db.scalar(select(ConnectedAccount).where(ConnectedAccount.workspace_id==workspace_id,ConnectedAccount.provider=="instagram_messaging",ConnectedAccount.provider_account_id==ig_id))
            ig_created=ig_row is None
            if not ig_row: ig_row=ConnectedAccount(id=str(uuid4()),workspace_id=workspace_id,provider="instagram_messaging",provider_account_id=ig_id); db.add(ig_row)
            ig_row.credentials_ciphertext=encrypt_secret(json.dumps({"access_token":page_token,"page_id":page_id}))
            ig_row.display_label="@"+ig.get("username") if ig.get("username") else (ig.get("name") or "Instagram professional account")
            ig_row.status="connected"; ig_row.provider_metadata={"page_id":page_id,"source":"meta_oauth"}
            _audit(db,workspace_id,actor_id,"connection.created" if ig_created else "connection.refreshed",ig_row.id,{"provider":"instagram_messaging"}); saved["instagram_messaging"]+=1
    db.commit()
    return RedirectResponse(url=f"{settings.web_base_url.rstrip('/')}/?connected=meta", status_code=303)

@router.get("")
def list_connections(workspace_id: str, x_actor_id: str = Depends(require_actor_id), db: Session = Depends(get_db)):
    require_workspace_membership(db, workspace_id, x_actor_id)
    rows = db.scalars(select(ConnectedAccount).where(ConnectedAccount.workspace_id == workspace_id)).all()
    return [{"id": a.id, "provider": a.provider, "provider_account_id": a.provider_account_id,
        "display_label": a.display_label, "status": a.status, "created_at": a.created_at} for a in rows]

@router.get("/gmail/start")
def gmail_oauth_start(workspace_id: str, x_actor_id: str = Depends(require_actor_id), db: Session = Depends(get_db)):
    require_workspace_membership(db, workspace_id, x_actor_id)
    if not settings.google_client_id or not settings.google_client_secret:
        raise HTTPException(status_code=503, detail="Google OAuth client is not configured")
    state = secrets.token_urlsafe(32)
    db.add(ProviderOAuthTransaction(id=str(uuid4()), state_hash=_meta_state_hash(state), workspace_id=workspace_id,
        actor_id=x_actor_id, provider="gmail", expires_at=datetime.now(timezone.utc) + __import__('datetime').timedelta(minutes=10)))
    db.commit()
    params = {"client_id": settings.google_client_id, "redirect_uri": settings.google_redirect_uri,
        "response_type": "code", "scope": settings.google_scopes, "access_type": "offline",
        "include_granted_scopes": "true", "prompt": "consent", "state": state}
    return {"authorization_url": "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(params), "expires_in": 600}

@public_router.get("/gmail/callback")
async def gmail_oauth_callback(code: str | None = None, state: str | None = None, error: str | None = None, db: Session = Depends(get_db)):
    if error or not code or not state:
        return RedirectResponse(url=f"{settings.web_base_url.rstrip('/')}/?connected=gmail_error", status_code=303)
    tx = db.scalar(select(ProviderOAuthTransaction).where(ProviderOAuthTransaction.state_hash == _meta_state_hash(state), ProviderOAuthTransaction.provider == "gmail"))
    if tx is None:
        raise HTTPException(status_code=400, detail="Invalid or already-used Google OAuth state")
    workspace_id, actor_id, expires_at = tx.workspace_id, tx.actor_id, tx.expires_at
    db.delete(tx); db.commit()
    if expires_at.replace(tzinfo=timezone.utc) < datetime.now(timezone.utc):
        raise HTTPException(status_code=400, detail="Google OAuth state expired")
    require_workspace_membership(db, workspace_id, actor_id)
    try:
        tokens = await providers.google_exchange_code(code)
        profile = await providers.google_profile(tokens["access_token"])
    except Exception as exc:
        raise HTTPException(status_code=502, detail="Google authorization failed; no connection was saved") from exc
    existing = db.scalar(select(ConnectedAccount).where(ConnectedAccount.workspace_id == workspace_id,
        ConnectedAccount.provider == "gmail", ConnectedAccount.provider_account_id == profile["emailAddress"]))
    account = existing or ConnectedAccount(id=str(uuid4()), workspace_id=workspace_id, provider="gmail",
        provider_account_id=profile["emailAddress"])
    # Refresh token is retained when Google omits it on a subsequent consent.
    old = {}
    if existing and existing.credentials_ciphertext:
        try: old = __import__('json').loads(decrypt_secret(existing.credentials_ciphertext))
        except Exception: old = {}
    tokens["refresh_token"] = tokens.get("refresh_token") or old.get("refresh_token")
    tokens["expires_at"] = int(datetime.now(timezone.utc).timestamp()) + int(tokens.get("expires_in", 3600))
    account.credentials_ciphertext = encrypt_secret(__import__('json').dumps(tokens))
    account.status = "connected"; account.display_label = profile["emailAddress"]
    account.provider_metadata = {"history_id": profile.get("historyId"), "scopes": settings.google_scopes.split()}
    if not existing: db.add(account)
    _audit(db, workspace_id, actor_id, "connection.created" if not existing else "connection.refreshed", account.id, {"provider":"gmail"})
    db.commit()
    return RedirectResponse(url=f"{settings.web_base_url.rstrip('/')}/?connected=gmail", status_code=303)

@router.post("/telegram")
async def connect_telegram(payload: TelegramConnect, x_actor_id: str = Depends(require_actor_id), db: Session = Depends(get_db)):
    require_workspace_membership(db, payload.workspace_id, x_actor_id)
    try: bot = await providers.telegram_get_me(payload.bot_token)
    except Exception as exc: raise HTTPException(status_code=400, detail="Telegram bot token validation failed") from exc
    account = db.scalar(select(ConnectedAccount).where(ConnectedAccount.workspace_id == payload.workspace_id,
        ConnectedAccount.provider == "telegram", ConnectedAccount.provider_account_id == str(bot["id"])))
    created = account is None
    if not account: account = ConnectedAccount(id=str(uuid4()), workspace_id=payload.workspace_id, provider="telegram", provider_account_id=str(bot["id"])); db.add(account)
    webhook_secret = (account.provider_metadata or {}).get("webhook_secret") if not created else None
    webhook_secret = webhook_secret or secrets.token_urlsafe(32)
    webhook_url = f"{settings.public_base_url.rstrip('/')}/v1/connections/webhooks/telegram/{bot['id']}"
    try: await providers.telegram_set_webhook(payload.bot_token, webhook_url, webhook_secret)
    except Exception as exc: raise HTTPException(status_code=502, detail="Telegram bot validated but webhook registration failed") from exc
    account.credentials_ciphertext = encrypt_secret(payload.bot_token); account.status = "connected"
    account.display_label = payload.label or f"@{bot.get('username', 'Telegram bot')}"
    account.provider_metadata = {"username":bot.get("username"), "bot_name":bot.get("first_name"), "webhook_secret":webhook_secret}
    _audit(db, payload.workspace_id, x_actor_id, "connection.created" if created else "connection.refreshed", account.id, {"provider":"telegram"})
    db.commit()
    return {"status":"connected", "provider":"telegram", "account_id":account.id, "bot_username":bot.get("username")}

@router.post("/whatsapp")
async def connect_whatsapp(payload: WhatsAppConnect, x_actor_id: str = Depends(require_actor_id), db: Session = Depends(get_db)):
    require_workspace_membership(db, payload.workspace_id, x_actor_id)
    try: profile = await providers.whatsapp_verify(payload.phone_number_id, payload.access_token)
    except Exception as exc: raise HTTPException(status_code=400, detail="WhatsApp Business credential validation failed") from exc
    account = db.scalar(select(ConnectedAccount).where(ConnectedAccount.workspace_id == payload.workspace_id,
        ConnectedAccount.provider == "whatsapp_business", ConnectedAccount.provider_account_id == payload.phone_number_id))
    created = account is None
    if not account: account = ConnectedAccount(id=str(uuid4()), workspace_id=payload.workspace_id, provider="whatsapp_business", provider_account_id=payload.phone_number_id); db.add(account)
    account.credentials_ciphertext = encrypt_secret(payload.access_token); account.status = "connected"
    account.display_label = payload.label or profile.get("display_phone_number")
    account.provider_metadata = {"display_phone_number":profile.get("display_phone_number"), "verified_name":profile.get("verified_name")}
    _audit(db, payload.workspace_id, x_actor_id, "connection.created" if created else "connection.refreshed", account.id, {"provider":"whatsapp_business"})
    db.commit()
    return {"status":"connected", "provider":"whatsapp_business", "account_id":account.id, "phone_number":profile.get("display_phone_number")}

@router.post("/{account_id}/gmail/drafts")
async def create_gmail_draft(account_id: str, workspace_id: str, payload: GmailSend, x_actor_id: str = Depends(require_actor_id), db: Session = Depends(get_db)):
    require_workspace_membership(db, workspace_id, x_actor_id)
    account = _account(db, workspace_id, account_id, "gmail")
    tokens = await _gmail_tokens(account, db)
    try: result = await providers.gmail_create_draft(tokens["access_token"], payload.to, payload.subject, payload.body)
    except Exception as exc: raise HTTPException(status_code=502, detail="Gmail draft creation failed") from exc
    _audit(db, workspace_id, x_actor_id, "message.drafted", account.id, {"provider":"gmail", "draft_id":result.get("id")}); db.commit()
    return {"status":"drafted", "provider":"gmail", "draft_id":result.get("id")}

@router.post("/{account_id}/gmail/send")
async def send_gmail(account_id: str, workspace_id: str, payload: GmailSend, x_actor_id: str = Depends(require_actor_id), x_rani_confirmed: bool = Header(default=False), db: Session = Depends(get_db)):
    membership = require_workspace_membership(db, workspace_id, x_actor_id)
    _require_send_confirmation(membership, x_rani_confirmed)
    account = _account(db, workspace_id, account_id, "gmail")
    tokens = await _gmail_tokens(account, db)
    try: result = await providers.gmail_send(tokens["access_token"], payload.to, payload.subject, payload.body)
    except Exception as exc: raise HTTPException(status_code=502, detail="Gmail send failed") from exc
    _audit(db, workspace_id, x_actor_id, "message.sent", account.id, {"provider":"gmail", "message_id":result.get("id")}); db.commit()
    return {"status":"sent", "provider":"gmail", "message_id":result.get("id")}

@router.post("/{account_id}/gmail/sync")
async def sync_gmail_conversations(account_id: str, workspace_id: str, limit: int = Query(50, ge=1, le=100),
                                   q: str = "", x_actor_id: str = Depends(require_actor_id),
                                   db: Session = Depends(get_db)):
    """Incrementally sync Gmail into RANI's unified timeline, with an initial backfill."""
    require_workspace_membership(db, workspace_id, x_actor_id)
    account = _account(db, workspace_id, account_id, "gmail")
    tokens = await _gmail_tokens(account, db)
    metadata = dict(account.provider_metadata or {})
    start_history_id = metadata.get("history_id")
    try:
        message_ids: list[str] = []
        mode = "incremental" if start_history_id else "initial"
        next_history_id = None
        if start_history_id:
            try:
                history = await providers.gmail_list_history(tokens["access_token"], str(start_history_id), limit)
                next_history_id = history.get("historyId") or start_history_id
                for record in history.get("history", []) or []:
                    for added in record.get("messagesAdded", []) or []:
                        message_id = (added.get("message") or {}).get("id")
                        if message_id and message_id not in message_ids:
                            message_ids.append(str(message_id))
            except providers.httpx.HTTPStatusError as exc:
                # Gmail returns 404 when a history cursor has expired; recover with a bounded backfill.
                if exc.response is None or exc.response.status_code != 404:
                    raise
                mode = "history_reset_backfill"
                # Capture the new cursor before backfill so messages arriving during it
                # remain visible to the next incremental history request.
                profile = await providers.google_profile(tokens["access_token"])
                next_history_id = str(profile.get("historyId") or "")
                listing = await providers.gmail_list_messages(tokens["access_token"], q, limit)
                message_ids = [str(item["id"]) for item in listing.get("messages", []) or [] if item.get("id")]
        else:
            # Establish the history cursor before backfill to avoid a list/profile race.
            profile = await providers.google_profile(tokens["access_token"])
            next_history_id = str(profile.get("historyId") or "")
            listing = await providers.gmail_list_messages(tokens["access_token"], q, limit)
            message_ids = [str(item["id"]) for item in listing.get("messages", []) or [] if item.get("id")]
        synced = 0
        for message_id in message_ids:
            full = await providers.gmail_get_message(tokens["access_token"], message_id)
            normalized = normalize_gmail_message(db, account, full)
            if normalized is not None:
                synced += 1
        # Save the cursor only after the selected batch has committed successfully.
        next_history_id = str(next_history_id or start_history_id or "")
        if next_history_id:
            metadata["history_id"] = next_history_id
            account.provider_metadata = metadata
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=502, detail="Gmail sync failed; no partial sync was committed") from exc
    return {"status": "synced", "provider": "gmail", "mode": mode,
            "messages_processed": synced, "message_ids_seen": len(message_ids),
            "history_cursor_saved": bool(next_history_id)}

@router.get("/{account_id}/gmail/messages")
async def list_gmail(account_id: str, workspace_id: str, q: str = "", limit: int = Query(20, ge=1, le=100), x_actor_id: str = Depends(require_actor_id), db: Session = Depends(get_db)):
    require_workspace_membership(db, workspace_id, x_actor_id); account = _account(db, workspace_id, account_id, "gmail")
    tokens = await _gmail_tokens(account, db)
    try: result = await providers.gmail_list_messages(tokens["access_token"], q, limit)
    except Exception as exc: raise HTTPException(status_code=502, detail="Gmail message retrieval failed") from exc
    return result

@router.post("/{account_id}/telegram/send")
async def send_telegram(account_id: str, workspace_id: str, payload: TelegramSend, x_actor_id: str = Depends(require_actor_id), x_rani_confirmed: bool = Header(default=False), db: Session = Depends(get_db)):
    membership = require_workspace_membership(db, workspace_id, x_actor_id); _require_send_confirmation(membership, x_rani_confirmed); account = _account(db, workspace_id, account_id, "telegram")
    token = decrypt_secret(account.credentials_ciphertext)
    try: result = await providers.telegram_send(token, payload.chat_id, payload.text)
    except Exception as exc: raise HTTPException(status_code=502, detail="Telegram send failed") from exc
    _audit(db, workspace_id, x_actor_id, "message.sent", account.id, {"provider":"telegram", "message_id":result.get("message_id")}); db.commit()
    return {"status":"sent", "provider":"telegram", "message_id":result.get("message_id")}

@router.post("/{account_id}/whatsapp/send")
async def send_whatsapp(account_id: str, workspace_id: str, payload: WhatsAppSend, x_actor_id: str = Depends(require_actor_id), x_rani_confirmed: bool = Header(default=False), db: Session = Depends(get_db)):
    membership = require_workspace_membership(db, workspace_id, x_actor_id); _require_send_confirmation(membership, x_rani_confirmed); account = _account(db, workspace_id, account_id, "whatsapp_business")
    token = decrypt_secret(account.credentials_ciphertext)
    try: result = await providers.whatsapp_send(account.provider_account_id, token, payload.to, payload.text)
    except Exception as exc: raise HTTPException(status_code=502, detail="WhatsApp message send failed") from exc
    _audit(db, workspace_id, x_actor_id, "message.sent", account.id, {"provider":"whatsapp_business"}); db.commit()
    return {"status":"sent", "provider":"whatsapp_business", "provider_result":result}

@router.delete("/{account_id}")
def disconnect(account_id: str, workspace_id: str, x_actor_id: str = Depends(require_actor_id), db: Session = Depends(get_db)):
    require_workspace_membership(db, workspace_id, x_actor_id)
    account = db.scalar(select(ConnectedAccount).where(ConnectedAccount.id == account_id, ConnectedAccount.workspace_id == workspace_id))
    if not account: raise HTTPException(status_code=404, detail="Connected account not found")
    account.status = "disconnected"; account.credentials_ciphertext = None
    _audit(db, workspace_id, x_actor_id, "connection.disconnected", account.id, {"provider":account.provider}); notify_workspace(db, workspace_id, "connections", "App disconnected", f"The {account.provider} connection was disconnected.", f"connection:{account.id}:disconnected", "connected_account", account.id, {"provider": account.provider}); db.commit()
    return {"status":"disconnected", "account_id":account.id}


@public_router.get("/webhooks/meta")
def verify_meta_webhook(mode: str | None = Query(default=None, alias="hub.mode"), token: str | None = Query(default=None, alias="hub.verify_token"), challenge: str | None = Query(default=None, alias="hub.challenge")):
    if mode == "subscribe" and settings.webhook_verify_token and hmac.compare_digest(token or "", settings.webhook_verify_token):
        return PlainTextResponse(challenge or "")
    raise HTTPException(status_code=403, detail="Meta webhook verification failed")

@public_router.post("/webhooks/meta")
async def receive_meta_webhook(request: __import__('fastapi').Request, db: Session = Depends(get_db)):
    if not settings.meta_app_secret:
        raise HTTPException(status_code=503, detail="Meta webhook signature verification is not configured")
    raw = await request.body()
    signature = request.headers.get("X-Hub-Signature-256", "")
    expected = "sha256=" + hmac.new(settings.meta_app_secret.encode(), raw, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature, expected):
        raise HTTPException(status_code=401, detail="Invalid Meta webhook signature")
    try: payload = json.loads(raw)
    except Exception as exc: raise HTTPException(status_code=400, detail="Invalid JSON") from exc
    saved = 0
    for entry in payload.get("entry", []):
        external_id = str(entry.get("id") or "")
        if not external_id: continue
        accounts = db.scalars(select(ConnectedAccount).where(ConnectedAccount.provider_account_id == external_id,
            ConnectedAccount.provider.in_(["facebook_messenger", "instagram_messaging"]), ConnectedAccount.status == "connected")).all()
        for account in accounts:
            for item in entry.get("messaging", []):
                message = item.get("message") or {}
                if message.get("is_echo"):
                    continue
                event_id = str(message.get("mid") or "")
                if not event_id: continue
                exists = db.scalar(select(InboundEvent.id).where(InboundEvent.connected_account_id == account.id, InboundEvent.provider_event_id == event_id))
                if exists: continue
                event = InboundEvent(id=str(uuid4()), workspace_id=account.workspace_id, connected_account_id=account.id,
                    provider=account.provider, provider_event_id=event_id, payload=item)
                db.add(event); saved += 1
    db.commit()
    return {"received":True, "stored":saved}

@public_router.get("/webhooks/whatsapp")
def verify_whatsapp_webhook(mode: str | None = Query(default=None, alias="hub.mode"), token: str | None = Query(default=None, alias="hub.verify_token"), challenge: str | None = Query(default=None, alias="hub.challenge")):
    if mode == "subscribe" and settings.webhook_verify_token and hmac.compare_digest(token or "", settings.webhook_verify_token):
        return PlainTextResponse(challenge or "")
    raise HTTPException(status_code=403, detail="Webhook verification failed")

@public_router.post("/webhooks/whatsapp")
async def receive_whatsapp_webhook(request: __import__('fastapi').Request, db: Session = Depends(get_db)):
    if settings.environment == "production" and not settings.whatsapp_app_secret:
        raise HTTPException(status_code=503, detail="WhatsApp webhook signature verification is not configured")
    raw = await request.body()
    if settings.whatsapp_app_secret:
        signature = request.headers.get("X-Hub-Signature-256", "")
        expected = "sha256=" + hmac.new(settings.whatsapp_app_secret.encode(), raw, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature, expected): raise HTTPException(status_code=401, detail="Invalid webhook signature")
    try: payload = json.loads(raw)
    except Exception as exc: raise HTTPException(status_code=400, detail="Invalid JSON") from exc
    saved = 0
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {}); phone_id = (value.get("metadata") or {}).get("phone_number_id")
            if not phone_id: continue
            account = db.scalar(select(ConnectedAccount).where(ConnectedAccount.provider == "whatsapp_business", ConnectedAccount.provider_account_id == str(phone_id), ConnectedAccount.status == "connected"))
            if not account: continue
            for message in value.get("messages", []):
                event_id = str(message.get("id") or "")
                if not event_id: continue
                exists = db.scalar(select(InboundEvent.id).where(InboundEvent.connected_account_id == account.id, InboundEvent.provider_event_id == event_id))
                if exists: continue
                event = InboundEvent(id=str(uuid4()), workspace_id=account.workspace_id, connected_account_id=account.id, provider="whatsapp_business", provider_event_id=event_id, payload=message)
                db.add(event); saved += 1
    db.commit(); return {"received":True, "stored":saved}

@public_router.post("/webhooks/telegram/{bot_id}")
async def receive_telegram_webhook(bot_id: str, request: __import__('fastapi').Request, db: Session = Depends(get_db)):
    supplied = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
    accounts = db.scalars(select(ConnectedAccount).where(ConnectedAccount.provider == "telegram", ConnectedAccount.provider_account_id == str(bot_id), ConnectedAccount.status == "connected")).all()
    account = next((a for a in accounts if hmac.compare_digest(str((a.provider_metadata or {}).get("webhook_secret", "")), supplied) and supplied), None)
    if not account: raise HTTPException(status_code=401, detail="Invalid Telegram webhook secret")
    payload = await request.json(); event_id = str(payload.get("update_id", ""))
    if event_id:
        exists = db.scalar(select(InboundEvent.id).where(InboundEvent.connected_account_id == account.id, InboundEvent.provider_event_id == event_id))
        if not exists:
            event = InboundEvent(id=str(uuid4()), workspace_id=account.workspace_id, connected_account_id=account.id, provider="telegram", provider_event_id=event_id, payload=payload)
            db.add(event); db.commit()
    return {"received":True}

@router.get("/{account_id}/events")
def list_inbound_events(account_id: str, workspace_id: str, limit: int = Query(50, ge=1, le=200), x_actor_id: str = Depends(require_actor_id), db: Session = Depends(get_db)):
    require_workspace_membership(db, workspace_id, x_actor_id)
    account = db.scalar(select(ConnectedAccount).where(ConnectedAccount.id == account_id, ConnectedAccount.workspace_id == workspace_id, ConnectedAccount.status == "connected"))
    if not account: raise HTTPException(status_code=404, detail="Connected account not found")
    rows = db.scalars(select(InboundEvent).where(InboundEvent.connected_account_id == account_id).order_by(InboundEvent.received_at.desc()).limit(limit)).all()
    return [{"id":e.id, "provider":e.provider, "provider_event_id":e.provider_event_id, "payload":e.payload, "received_at":e.received_at} for e in rows]


@router.get("/activity")
def list_workspace_activity(workspace_id: str, limit: int = Query(50, ge=1, le=200),
                            x_actor_id: str = Depends(require_actor_id), db: Session = Depends(get_db)):
    """Return the workspace audit timeline without exposing secrets or raw provider payloads."""
    require_workspace_membership(db, workspace_id, x_actor_id)
    rows = db.scalars(select(AuditEvent).where(AuditEvent.workspace_id == workspace_id)
                      .order_by(AuditEvent.created_at.desc()).limit(limit)).all()
    return [{
        "id": event.id,
        "event_type": event.event_type,
        "target_type": event.target_type,
        "target_id": event.target_id,
        "details": event.details or {},
        "created_at": event.created_at,
    } for event in rows]


@router.get("/conversations")
def list_conversations(workspace_id: str, provider: str | None = None, limit: int = Query(50, ge=1, le=200),
                      x_actor_id: str = Depends(require_actor_id), db: Session = Depends(get_db)):
    require_workspace_membership(db, workspace_id, x_actor_id)
    query = select(Conversation).where(Conversation.workspace_id == workspace_id)
    if provider: query = query.where(Conversation.provider == provider)
    rows = db.scalars(query.order_by(Conversation.last_message_at.desc()).limit(limit)).all()
    results = []
    for c in rows:
        item = {"id":c.id, "provider":c.provider, "account_id":c.connected_account_id,
                "participant_id":c.participant_id, "participant_name":c.participant_name,
                "last_message_at":c.last_message_at, "last_message_preview":c.last_message_preview}
        if c.provider == "gmail":
            latest = db.scalar(select(Message).where(Message.conversation_id == c.id,
                Message.direction == "inbound").order_by(Message.provider_timestamp.desc()).limit(1))
            metadata = (latest.raw_metadata or {}) if latest else {}
            item["gmail_subject"] = metadata.get("subject")
            item["gmail_reply_ready"] = bool(metadata.get("message_id_header"))
        results.append(item)
    return results

@router.get("/conversations/search")
def search_conversations(workspace_id: str, q: str = Query(..., min_length=2, max_length=200),
                         provider: str | None = None, account_id: str | None = None,
                         limit: int = Query(50, ge=1, le=100),
                         x_actor_id: str = Depends(require_actor_id), db: Session = Depends(get_db)):
    """Search indexed conversation text inside the caller's selected workspace only."""
    require_workspace_membership(db, workspace_id, x_actor_id)
    # Treat SQL LIKE metacharacters as literal user input.
    escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    pattern = f"%{escaped}%"
    query = (select(Message, Conversation)
        .join(Conversation, Message.conversation_id == Conversation.id)
        .where(Message.workspace_id == workspace_id, Conversation.workspace_id == workspace_id)
        .where(or_(Message.body.ilike(pattern, escape="\\"),
                   Message.sender_id.ilike(pattern, escape="\\"),
                   Conversation.participant_id.ilike(pattern, escape="\\"),
                   Conversation.participant_name.ilike(pattern, escape="\\"),
                   cast(Message.raw_metadata, String).ilike(pattern, escape="\\"))))
    if provider:
        query = query.where(Message.provider == provider)
    if account_id:
        query = query.where(Message.connected_account_id == account_id)
    rows = db.execute(query.order_by(Message.provider_timestamp.desc()).limit(limit)).all()
    return [{"message_id": message.id, "conversation_id": conversation.id,
        "provider": message.provider, "account_id": message.connected_account_id,
        "participant_id": conversation.participant_id, "participant_name": conversation.participant_name,
        "direction": message.direction, "body": message.body[:1000],
        "content_type": message.content_type, "timestamp": message.provider_timestamp,
        "subject": (message.raw_metadata or {}).get("subject")}
        for message, conversation in rows]

@router.get("/conversations/{conversation_id}/messages")
def conversation_messages(conversation_id: str, workspace_id: str, limit: int = Query(100, ge=1, le=500),
                          before: str | None = None, x_actor_id: str = Depends(require_actor_id),
                          db: Session = Depends(get_db)):
    require_workspace_membership(db, workspace_id, x_actor_id)
    conversation = db.scalar(select(Conversation).where(Conversation.id == conversation_id,
                                      Conversation.workspace_id == workspace_id))
    if not conversation: raise HTTPException(status_code=404, detail="Conversation not found")
    query = select(Message).where(Message.conversation_id == conversation_id, Message.workspace_id == workspace_id)
    if before:
        try: cutoff = datetime.fromisoformat(before.replace("Z", "+00:00"))
        except ValueError: raise HTTPException(status_code=422, detail="Invalid before timestamp")
        query = query.where(Message.provider_timestamp < cutoff)
    rows = db.scalars(query.order_by(Message.provider_timestamp.desc()).limit(limit)).all()
    return [{"id":m.id, "provider_message_id":m.provider_message_id, "provider":m.provider,
             "direction":m.direction, "sender_id":m.sender_id, "sender_name":m.sender_name,
             "body":m.body, "content_type":m.content_type, "timestamp":m.provider_timestamp}
            for m in reversed(rows)]

@router.post("/process-pending")
def process_pending(workspace_id: str, limit: int = Query(100, ge=1, le=500),
                    x_actor_id: str = Depends(require_actor_id), db: Session = Depends(get_db)):
    require_workspace_membership(db, workspace_id, x_actor_id)
    return {"processed": process_pending_events(db, workspace_id, limit)}

@router.get("/webhook-queue")
def webhook_queue_status(workspace_id: str, limit: int = Query(50, ge=1, le=200),
                         x_actor_id: str = Depends(require_actor_id), db: Session = Depends(get_db)):
    """Expose safe queue health metadata; never return raw webhook payloads."""
    require_workspace_membership(db, workspace_id, x_actor_id)
    from sqlalchemy import func
    counts = dict(db.query(InboundEvent.processing_status, func.count(InboundEvent.id))
                  .filter(InboundEvent.workspace_id == workspace_id)
                  .group_by(InboundEvent.processing_status).all())
    rows = db.scalars(select(InboundEvent).where(InboundEvent.workspace_id == workspace_id,
        InboundEvent.processing_status.in_(["pending", "dead"]))
        .order_by(InboundEvent.received_at.desc()).limit(limit)).all()
    return {"counts": counts, "events": [{"id": e.id, "provider": e.provider,
        "status": e.processing_status, "attempts": e.attempt_count,
        "received_at": e.received_at, "available_at": e.available_at,
        "last_error": (e.last_error.split(":", 1)[0] if e.last_error else None)} for e in rows]}


@router.get("/health")
def connection_health(workspace_id: str, x_actor_id: str = Depends(require_actor_id), db: Session = Depends(get_db)):
    """Report locally observable connection and queue health without exposing secrets."""
    require_workspace_membership(db, workspace_id, x_actor_id)
    now = datetime.now(timezone.utc)
    accounts = db.scalars(select(ConnectedAccount).where(ConnectedAccount.workspace_id == workspace_id).order_by(ConnectedAccount.provider, ConnectedAccount.display_label)).all()
    items = []
    for account in accounts:
        state = account.status
        reason = None
        expires_at = None
        if not account.credentials_ciphertext:
            state, reason = "action_required", "credentials_missing"
        elif account.status != "connected":
            state, reason = "action_required", "provider_connection_not_active"
        elif account.provider == "gmail":
            try:
                token_data = json.loads(decrypt_secret(account.credentials_ciphertext))
                expiry = token_data.get("expires_at")
                if expiry is not None:
                    expires_at = datetime.fromtimestamp(int(expiry), timezone.utc)
                    if expires_at <= now:
                        state, reason = "action_required", "access_token_expired"
                    elif expires_at <= now + __import__('datetime').timedelta(minutes=10):
                        state, reason = "attention", "access_token_expiring_soon"
            except Exception:
                state, reason = "action_required", "credential_record_unreadable"
        items.append({"account_id": account.id, "provider": account.provider,
            "label": account.display_label or account.provider_account_id, "status": state,
            "reason": reason, "token_expires_at": expires_at})
    from sqlalchemy import func
    queue_counts = dict(db.query(InboundEvent.processing_status, func.count(InboundEvent.id))
        .filter(InboundEvent.workspace_id == workspace_id).group_by(InboundEvent.processing_status).all())
    oldest_pending = db.scalar(select(func.min(InboundEvent.received_at)).where(
        InboundEvent.workspace_id == workspace_id, InboundEvent.processing_status == "pending"))
    oldest_dead = db.scalar(select(func.min(InboundEvent.received_at)).where(
        InboundEvent.workspace_id == workspace_id, InboundEvent.processing_status == "dead"))
    def queue_age_seconds(timestamp):
        if timestamp is None:
            return None
        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=timezone.utc)
        return max(0, int((now - timestamp).total_seconds()))
    queue_age = {"oldest_pending_seconds": queue_age_seconds(oldest_pending),
                 "oldest_dead_letter_seconds": queue_age_seconds(oldest_dead)}
    workers = db.scalars(select(WorkerHeartbeat).where(WorkerHeartbeat.service_name == "webhook-worker")
        .order_by(WorkerHeartbeat.last_seen_at.desc()).limit(10)).all()
    dead_events = db.scalars(select(InboundEvent).where(InboundEvent.workspace_id == workspace_id,
        InboundEvent.processing_status == "dead").order_by(InboundEvent.received_at.desc()).limit(20)).all()
    worker_items = []
    for worker in workers:
        seen = worker.last_seen_at
        if seen.tzinfo is None: seen = seen.replace(tzinfo=timezone.utc)
        age = max(0, int((now - seen).total_seconds()))
        worker_meta = worker.metadata_json or {}
        heartbeat_status = "healthy" if age <= 30 else "stale"
        cycle_status = worker_meta.get("last_cycle_status", "unknown")
        # A fresh heartbeat with repeated cycle failures is alive but degraded.
        if heartbeat_status == "healthy" and int(worker_meta.get("consecutive_failures", 0)) > 0:
            heartbeat_status = "degraded"
        worker_items.append({"instance_id": worker.instance_id, "last_seen_at": worker.last_seen_at,
            "age_seconds": age, "status": heartbeat_status,
            "last_cycle_status": cycle_status,
            "last_cycle_finished_at": worker_meta.get("last_cycle_finished_at"),
            "consecutive_failures": int(worker_meta.get("consecutive_failures", 0)),
            "total_processed": int(worker_meta.get("total_processed", 0)),
            "last_processed_count": int(worker_meta.get("last_processed_count", 0)),
            "last_error_type": worker_meta.get("last_error_type"),
            "workspace_failures": int(worker_meta.get("workspace_failures", 0))})
    return {"accounts": items, "webhook_queue": queue_counts, "webhook_queue_age": queue_age,
        "workers": worker_items, "worker_monitoring": "heartbeat_enabled",
        "dead_letter_events": [{"id": e.id, "provider": e.provider, "attempts": e.attempt_count,
            "received_at": e.received_at, "error_type": (e.last_error.split(":", 1)[0] if e.last_error else None)}
            for e in dead_events]}


@router.post("/{account_id}/check")
async def check_connection(account_id: str, workspace_id: str,
                           x_actor_id: str = Depends(require_actor_id), db: Session = Depends(get_db)):
    """Perform an explicit live credential check; only workspace owners/admins may probe providers."""
    membership = require_workspace_membership(db, workspace_id, x_actor_id)
    if membership.role not in {"owner", "admin"}:
        raise HTTPException(status_code=403, detail="Only workspace owners or admins can check provider connections")
    account = db.scalar(select(ConnectedAccount).where(
        ConnectedAccount.id == account_id, ConnectedAccount.workspace_id == workspace_id))
    if account is None:
        raise HTTPException(status_code=404, detail="Connected account not found")
    if not account.credentials_ciphertext:
        return {"account_id": account.id, "status": "action_required", "reason": "credentials_missing", "checked_at": datetime.now(timezone.utc)}

    try:
        if account.provider == "gmail":
            tokens = await _gmail_tokens(account, db)
            profile = await providers.google_profile(tokens["access_token"])
            if profile.get("emailAddress") and profile["emailAddress"].lower() != account.provider_account_id.lower():
                raise ValueError("Gmail profile does not match the connected account")
        elif account.provider == "telegram":
            bot = await providers.telegram_get_me(decrypt_secret(account.credentials_ciphertext))
            if str(bot.get("id")) != account.provider_account_id:
                raise ValueError("Telegram bot identity does not match the connected account")
        elif account.provider == "whatsapp_business":
            profile = await providers.whatsapp_verify(account.provider_account_id, decrypt_secret(account.credentials_ciphertext))
            if str(profile.get("id", account.provider_account_id)) != account.provider_account_id:
                raise ValueError("WhatsApp phone identity does not match the connected account")
        elif account.provider in {"facebook_messenger", "instagram_messaging"}:
            credentials = json.loads(decrypt_secret(account.credentials_ciphertext))
            page_id = str((account.provider_metadata or {}).get("page_id") or credentials.get("page_id") or account.provider_account_id)
            profile = await providers.meta_verify_page(page_id, credentials.get("access_token", ""))
            if str(profile.get("id")) != page_id:
                raise ValueError("Meta Page identity does not match the connected account")
        else:
            return {"account_id": account.id, "status": "unsupported", "reason": "provider_check_not_supported", "checked_at": datetime.now(timezone.utc)}
        state, reason = "healthy", None
        account.status = "connected"
    except Exception as exc:
        # Distinguish credential rejection from transient provider/network failures.
        import httpx
        response = getattr(exc, "response", None)
        code = getattr(response, "status_code", None)
        if code in {401, 403}:
            state, reason = "action_required", "provider_rejected_credentials"
            account.status = "attention"
        elif isinstance(exc, (ValueError, KeyError, TypeError)):
            state, reason = "action_required", "provider_identity_mismatch"
            account.status = "attention"
        else:
            state, reason = "unknown", "provider_check_unavailable"
        checked_at = datetime.now(timezone.utc)
        metadata = dict(account.provider_metadata or {})
        metadata["last_health_check"] = {"at": checked_at.isoformat(), "status": state, "reason": reason}
        account.provider_metadata = metadata
        _audit(db, workspace_id, x_actor_id, "connection.health_check", account.id,
               {"provider": account.provider, "status": state, "reason": reason})
        db.commit()
        return {"account_id": account.id, "status": state, "reason": reason, "checked_at": checked_at}

    checked_at = datetime.now(timezone.utc)
    metadata = dict(account.provider_metadata or {})
    metadata["last_health_check"] = {"at": checked_at.isoformat(), "status": state, "reason": reason}
    account.provider_metadata = metadata
    _audit(db, workspace_id, x_actor_id, "connection.health_check", account.id,
           {"provider": account.provider, "status": state})
    db.commit()
    return {"account_id": account.id, "status": state, "reason": reason, "checked_at": checked_at}


@router.post("/webhook-queue/{event_id}/requeue")
def requeue_dead_letter(event_id: str, workspace_id: str,
                        x_actor_id: str = Depends(require_actor_id), db: Session = Depends(get_db)):
    membership = require_workspace_membership(db, workspace_id, x_actor_id)
    if membership.role not in {"owner", "admin"}:
        raise HTTPException(status_code=403, detail="Only workspace owners or admins can requeue dead-letter events")
    event = db.scalar(select(InboundEvent).where(InboundEvent.id == event_id,
        InboundEvent.workspace_id == workspace_id, InboundEvent.processing_status == "dead"))
    if event is None:
        raise HTTPException(status_code=404, detail="Dead-letter event not found")
    event.processing_status = "pending"
    event.attempt_count = 0
    event.available_at = datetime.now(timezone.utc)
    event.locked_at = None
    event.processed_at = None
    event.last_error = None
    _audit(db, workspace_id, x_actor_id, "webhook.dead_letter.requeued", event.id,
        {"provider": event.provider, "manual_recovery": True})
    db.commit()
    return {"event_id": event.id, "status": "pending", "attempt_count": 0}
