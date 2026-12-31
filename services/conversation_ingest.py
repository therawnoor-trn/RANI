from datetime import datetime, timezone
import base64
from email.utils import parseaddr
from uuid import uuid4
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from app.models.audit import InboundEvent
from app.models.conversation import Conversation, Message


def _timestamp(value):
    try:
        if isinstance(value, (int, float)):
            return datetime.fromtimestamp(value, timezone.utc)
        if isinstance(value, str):
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    except (ValueError, OverflowError, OSError):
        pass
    return datetime.now(timezone.utc)


def normalize_event(db: Session, event: InboundEvent) -> Message | None:
    """Convert supported Telegram/WhatsApp inbound events into a shared message record."""
    payload = event.payload or {}
    if event.provider == "telegram":
        msg = payload.get("message") or payload.get("edited_message") or payload.get("channel_post") or payload.get("edited_channel_post")
        if not msg: return None
        chat = msg.get("chat") or {}; sender = msg.get("from") or {}
        external_thread = str(chat.get("id") or "")
        provider_id = f"{external_thread}:{msg.get('message_id') or event.provider_event_id}"
        sender_id = str(sender.get("id") or chat.get("id") or "unknown")
        sender_name = " ".join(x for x in [sender.get("first_name"), sender.get("last_name")] if x) or sender.get("username")
        body = msg.get("text") or msg.get("caption") or ""
        content_type = "text" if msg.get("text") else ("photo" if msg.get("photo") else "media" if any(k in msg for k in ("video", "document", "audio", "voice")) else "other")
        timestamp = _timestamp(msg.get("date"))
    elif event.provider in {"facebook_messenger", "instagram_messaging"}:
        message = payload.get("message") or {}
        sender = payload.get("sender") or {}
        external_thread = str(sender.get("id") or "")
        provider_id = str(message.get("mid") or event.provider_event_id)
        sender_id = external_thread
        sender_name = None
        body = str(message.get("text") or "")
        content_type = "text" if body else ("attachment" if message.get("attachments") else "other")
        timestamp = _timestamp(payload.get("timestamp"))
    elif event.provider == "whatsapp_business":
        external_thread = str(payload.get("from") or "")
        provider_id = str(payload.get("id") or event.provider_event_id)
        sender_id = external_thread
        sender_name = None
        kind = str(payload.get("type") or "other")
        content_type = kind
        body = (payload.get("text") or {}).get("body", "") if kind == "text" else (payload.get(kind) or {}).get("caption", "")
        timestamp = _timestamp(payload.get("timestamp"))
    else:
        return None
    if not external_thread or not provider_id: return None
    existing = db.scalar(select(Message).where(Message.connected_account_id == event.connected_account_id,
                                                Message.provider_message_id == provider_id))
    if existing: return existing
    conversation = db.scalar(select(Conversation).where(Conversation.connected_account_id == event.connected_account_id,
                                                         Conversation.provider_thread_id == external_thread))
    preview = (body or f"[{content_type}]")[:500]
    if conversation is None:
        conversation = Conversation(id=str(uuid4()), workspace_id=event.workspace_id,
            connected_account_id=event.connected_account_id, provider=event.provider,
            provider_thread_id=external_thread, participant_id=sender_id, participant_name=sender_name,
            last_message_at=timestamp, last_message_preview=preview)
        db.add(conversation); db.flush()
    else:
        if timestamp >= conversation.last_message_at:
            conversation.last_message_at = timestamp
            conversation.last_message_preview = preview
        if sender_name and not conversation.participant_name: conversation.participant_name = sender_name
    message = Message(id=str(uuid4()), workspace_id=event.workspace_id, conversation_id=conversation.id,
        connected_account_id=event.connected_account_id, provider=event.provider,
        provider_message_id=provider_id, direction="inbound", sender_id=sender_id,
        sender_name=sender_name, body=body or "", content_type=content_type,
        provider_timestamp=timestamp, raw_metadata={"event_id":event.provider_event_id})
    db.add(message)
    return message


def claim_pending_events(db: Session, workspace_id: str, limit: int = 100) -> list[tuple[str, str]]:
    """Atomically lease a bounded batch and return (event ID, ownership token).

    The token fences off workers whose lease expired and was reclaimed. A
    worker may finalize or retry an event only while its token still matches.
    """
    from datetime import timedelta
    from sqlalchemy import or_
    now = datetime.now(timezone.utc)
    stale_before = now - timedelta(minutes=5)
    candidates = db.scalars(select(InboundEvent).where(
        InboundEvent.workspace_id == workspace_id,
        or_(
            (InboundEvent.processing_status == "pending") & (InboundEvent.available_at <= now),
            (InboundEvent.processing_status == "processing") & (InboundEvent.locked_at <= stale_before),
        )
    ).order_by(InboundEvent.received_at.asc()).with_for_update(skip_locked=True).limit(max(1, min(limit, 500)))).all()
    claims: list[tuple[str, str]] = []
    for event in candidates:
        token = str(uuid4())
        event.processing_status = "processing"
        event.locked_at = now
        event.lease_token = token
        event.attempt_count = int(event.attempt_count or 0) + 1
        claims.append((event.id, token))
    db.commit()
    return claims


def process_pending_events(db: Session, workspace_id: str, limit: int = 100) -> int:
    """Process durable webhook events with fenced leases and bounded retries.

    Each event is committed independently. Conditional finalization ensures a
    worker whose lease was reclaimed cannot commit stale work or retry state.
    """
    from datetime import timedelta
    claims = claim_pending_events(db, workspace_id, limit)
    processed = 0
    for event_id, lease_token in claims:
        event = db.get(InboundEvent, event_id)
        if event is None or event.processing_status != "processing" or event.lease_token != lease_token:
            continue
        try:
            normalize_event(db, event)
            finalized = db.execute(update(InboundEvent).where(
                InboundEvent.id == event_id,
                InboundEvent.processing_status == "processing",
                InboundEvent.lease_token == lease_token,
            ).values(
                processing_status="processed",
                processed_at=datetime.now(timezone.utc),
                locked_at=None,
                lease_token=None,
                last_error=None,
            ))
            if finalized.rowcount != 1:
                db.rollback()
                continue
            db.commit()
            processed += 1
        except Exception as exc:
            db.rollback()
            current = db.get(InboundEvent, event_id)
            if current is None or current.processing_status != "processing" or current.lease_token != lease_token:
                continue
            if current.attempt_count >= 8:
                values = {"processing_status": "dead", "locked_at": None, "lease_token": None,
                          "last_error": type(exc).__name__[:500]}
            else:
                delay = min(3600, 15 * (2 ** max(0, current.attempt_count - 1)))
                values = {"processing_status": "pending", "locked_at": None, "lease_token": None,
                          "last_error": type(exc).__name__[:500],
                          "available_at": datetime.now(timezone.utc) + timedelta(seconds=delay)}
            released = db.execute(update(InboundEvent).where(
                InboundEvent.id == event_id,
                InboundEvent.processing_status == "processing",
                InboundEvent.lease_token == lease_token,
            ).values(**values))
            if released.rowcount != 1:
                db.rollback()
                continue
            if values["processing_status"] == "dead":
                from app.services.notifications import notify_workspace
                notify_workspace(db, current.workspace_id, "webhooks", "Webhook event needs attention",
                    f"An inbound {current.provider} event reached the retry limit and was moved to the dead-letter queue.",
                    f"webhook:{current.id}:dead", "inbound_event", current.id,
                    {"provider": current.provider, "attempt_count": current.attempt_count})
            db.commit()
    return processed


def _gmail_header(payload: dict, name: str) -> str:
    wanted = name.lower()
    for item in payload.get("headers", []) or []:
        if str(item.get("name", "")).lower() == wanted:
            return str(item.get("value", ""))
    return ""

def _gmail_body(payload: dict) -> tuple[str, str]:
    """Extract readable text without losing non-text message classification."""
    parts = payload.get("parts") or []
    if parts:
        candidates = [_gmail_body(part) for part in parts]
        for body, kind in candidates:
            if kind == "text" and body:
                return body, "text"
        for body, kind in candidates:
            if body:
                return body, kind
    data = (payload.get("body") or {}).get("data")
    mime = str(payload.get("mimeType") or "text/plain")
    if data:
        try:
            decoded = base64.urlsafe_b64decode(data + "=" * (-len(data) % 4)).decode("utf-8", errors="replace")
        except Exception:
            decoded = ""
        return decoded, "text" if mime.startswith("text/") else mime.split("/", 1)[0]
    return "", "text" if mime.startswith("text/") else mime.split("/", 1)[0]

def normalize_gmail_message(db: Session, account, payload: dict) -> Message | None:
    """Normalize a Gmail API full-message resource into the shared conversation model."""
    message_id = str(payload.get("id") or "")
    thread_id = str(payload.get("threadId") or message_id)
    if not message_id or not thread_id:
        return None
    existing = db.scalar(select(Message).where(Message.connected_account_id == account.id,
                                                Message.provider_message_id == message_id))
    if existing:
        return existing
    headers = payload.get("payload") or {}
    from_header = _gmail_header(headers, "From")
    to_header = _gmail_header(headers, "To")
    sender_email = parseaddr(from_header)[1] or from_header or "unknown"
    sender_name = parseaddr(from_header)[0] or None
    own_email = str(account.provider_account_id or "").lower()
    is_outbound = sender_email.lower() == own_email
    participant_header = to_header if is_outbound else from_header
    participant_email = parseaddr(participant_header)[1] or participant_header or "unknown"
    participant_name = parseaddr(participant_header)[0] or None
    body, content_type = _gmail_body(headers)
    subject = _gmail_header(headers, "Subject")
    rfc_message_id = _gmail_header(headers, "Message-ID")
    in_reply_to = _gmail_header(headers, "In-Reply-To")
    references = _gmail_header(headers, "References")
    if subject and not body:
        body = f"[Email] {subject}"
    try:
        timestamp = datetime.fromtimestamp(int(payload.get("internalDate", 0)) / 1000, timezone.utc)
    except (ValueError, TypeError, OverflowError, OSError):
        timestamp = datetime.now(timezone.utc)
    conversation = db.scalar(select(Conversation).where(Conversation.connected_account_id == account.id,
                                      Conversation.provider_thread_id == thread_id))
    preview = (body or subject or "[Email]")[:500]
    if conversation is None:
        conversation = Conversation(id=str(uuid4()), workspace_id=account.workspace_id,
            connected_account_id=account.id, provider="gmail", provider_thread_id=thread_id,
            participant_id=participant_email, participant_name=participant_name,
            last_message_at=timestamp, last_message_preview=preview)
        db.add(conversation); db.flush()
    elif timestamp >= conversation.last_message_at:
        conversation.last_message_at = timestamp
        conversation.last_message_preview = preview
    message = Message(id=str(uuid4()), workspace_id=account.workspace_id,
        conversation_id=conversation.id, connected_account_id=account.id, provider="gmail",
        provider_message_id=message_id, direction="outbound" if is_outbound else "inbound",
        sender_id=sender_email, sender_name=sender_name, body=body or subject or "",
        content_type=content_type, provider_timestamp=timestamp,
        raw_metadata={"thread_id": thread_id, "subject": subject, "from": from_header, "to": to_header,
                      "message_id_header": rfc_message_id, "in_reply_to": in_reply_to,
                      "references": references, "label_ids": payload.get("labelIds", [])})
    db.add(message)
    return message
