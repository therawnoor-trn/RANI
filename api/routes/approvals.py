from datetime import datetime, timezone, timedelta
from hashlib import sha256
import base64
import binascii
import json
import re
from uuid import uuid4
from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.security import require_api_key, require_actor_id
from app.core.workspaces import require_workspace_membership
from app.db.session import get_db
from app.models.approval import ActionApproval
from app.models.connected_account import ConnectedAccount
from app.models.conversation import Conversation, Message
from app.models.audit import AuditEvent
from app.services.secret_store import decrypt_secret
from app.connectors import providers
from app.services.notifications import notify_workspace

router = APIRouter(prefix="/v1/approvals", dependencies=[Depends(require_api_key)])

class ApprovalRequest(BaseModel):
    workspace_id: str
    account_id: str
    action: str = Field(pattern="^(gmail_send|telegram_send|whatsapp_send|facebook_messenger_send|instagram_messaging_send)$")
    payload: dict
    expires_in_seconds: int = Field(default=600, ge=60, le=3600)

def _hash(payload: dict) -> str:
    return sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()

def _audit(db, workspace_id, actor, event, approval_id, details=None):
    db.add(AuditEvent(id=str(uuid4()), workspace_id=workspace_id, actor_user_id=actor, event_type=event, target_type="action_approval", target_id=approval_id, details=details or {}))

@router.post("")
def create_approval(body: ApprovalRequest, x_actor_id: str = Depends(require_actor_id), db: Session = Depends(get_db)):
    member = require_workspace_membership(db, body.workspace_id, x_actor_id)
    account = db.scalar(select(ConnectedAccount).where(ConnectedAccount.id == body.account_id, ConnectedAccount.workspace_id == body.workspace_id, ConnectedAccount.status == "connected"))
    if not account: raise HTTPException(404, "Connected account not found")
    expected = {"gmail": "gmail_send", "telegram": "telegram_send", "whatsapp_business": "whatsapp_send", "facebook_messenger": "facebook_messenger_send", "instagram_messaging": "instagram_messaging_send"}.get(account.provider)
    if expected != body.action: raise HTTPException(422, "Action does not match connected provider")
    required = {"gmail_send": {"to", "subject", "body", "conversation_id"}, "telegram_send": {"chat_id", "text"}, "whatsapp_send": {"to", "text"}, "facebook_messenger_send": {"conversation_id", "text"}, "instagram_messaging_send": {"conversation_id", "text"}}[body.action]
    keys = set(body.payload)
    if body.action == "gmail_send":
        if not required.issubset(keys) or keys - required - {"attachments"}:
            raise HTTPException(422, "Gmail payload must contain required fields and optional attachments only")
        if any(not isinstance(body.payload.get(k), str) or not body.payload[k].strip() for k in required):
            raise HTTPException(422, "Gmail required fields must be non-empty strings")
    elif keys != required or any(not isinstance(v, str) or not v.strip() for v in body.payload.values()):
        raise HTTPException(422, "Payload must contain exactly the required non-empty string fields")
    payload = dict(body.payload)
    if body.action == "gmail_send" and "attachments" in payload:
        attachments = payload["attachments"]
        if not isinstance(attachments, list) or len(attachments) > 5:
            raise HTTPException(422, "Attach up to five files")
        total = 0
        allowed = {"application/pdf": b"%PDF-", "image/png": b"\x89PNG\r\n\x1a\n", "image/jpeg": b"\xff\xd8\xff"}
        clean = []
        for item in attachments:
            if not isinstance(item, dict) or set(item) != {"filename", "mime_type", "data_base64"}:
                raise HTTPException(422, "Invalid attachment structure")
            filename, mime_type, encoded = item["filename"], item["mime_type"], item["data_base64"]
            if not all(isinstance(v, str) and v.strip() for v in (filename, mime_type, encoded)):
                raise HTTPException(422, "Attachment fields must be non-empty strings")
            filename = filename.replace("\\", "/").split("/")[-1]
            if not filename or filename in {".", ".."} or len(filename) > 180 or re.search(r"[\r\n]", filename):
                raise HTTPException(422, "Invalid attachment filename")
            if mime_type not in {*allowed, "text/plain", "text/csv"}:
                raise HTTPException(422, "Attachment type is not allowed")
            try:
                data = base64.b64decode(encoded, validate=True)
            except (binascii.Error, ValueError):
                raise HTTPException(422, "Attachment data must be valid base64")
            if not data:
                raise HTTPException(422, "Empty attachments are not allowed")
            if mime_type in allowed and not data.startswith(allowed[mime_type]):
                raise HTTPException(422, "Attachment content does not match its declared file type")
            if mime_type in {"text/plain", "text/csv"}:
                try: data.decode("utf-8")
                except UnicodeDecodeError: raise HTTPException(422, "Text attachments must be UTF-8")
            total += len(data)
            if total > 5 * 1024 * 1024:
                raise HTTPException(413, "Total attachment size exceeds 5 MB")
            clean.append({"filename": filename, "mime_type": mime_type, "data_base64": base64.b64encode(data).decode("ascii")})
        payload["attachments"] = clean
    if body.action == "gmail_send":
        conversation = db.scalar(select(Conversation).where(Conversation.id == payload["conversation_id"],
            Conversation.workspace_id == body.workspace_id, Conversation.connected_account_id == account.id,
            Conversation.provider == "gmail"))
        if not conversation or conversation.participant_id.lower() != payload["to"].lower():
            raise HTTPException(422, "Gmail reply recipient does not match the selected conversation")
        latest = db.scalar(select(Message).where(Message.conversation_id == conversation.id,
            Message.direction == "inbound").order_by(Message.provider_timestamp.desc()).limit(1))
        metadata = (latest.raw_metadata or {}) if latest else {}
        rfc_id = metadata.get("message_id_header")
        if not conversation.provider_thread_id or not isinstance(rfc_id, str) or not rfc_id.strip():
            raise HTTPException(409, "This Gmail conversation has no verified reply headers. Sync the original email before replying.")
        payload.update({"thread_id": conversation.provider_thread_id, "in_reply_to": rfc_id,
                        "references": metadata.get("references") or rfc_id})
    approval = ActionApproval(id=str(uuid4()), workspace_id=body.workspace_id, connected_account_id=account.id, provider=account.provider, action=body.action, payload=payload, payload_hash=_hash(payload), requested_by=x_actor_id, status="pending", delivery_status="queued", expires_at=datetime.now(timezone.utc)+timedelta(seconds=body.expires_in_seconds))
    db.add(approval); _audit(db, body.workspace_id, x_actor_id, "action.approval_requested", approval.id, {"provider": account.provider, "action": body.action, "payload_hash": approval.payload_hash}); notify_workspace(db, body.workspace_id, "approvals", "Approval needs review", f"A {account.provider} action is waiting for approval.", f"approval:{approval.id}:requested", "approval", approval.id, {"provider": account.provider}); db.commit()
    return {"id": approval.id, "status": approval.status, "provider": approval.provider, "action": approval.action, "payload": approval.payload, "payload_hash": approval.payload_hash, "delivery_status": approval.delivery_status, "delivery_updated_at": approval.delivery_updated_at, "expires_at": approval.expires_at}

@router.get("")
def list_approvals(workspace_id: str, status: str | None = Query(default=None, pattern="^(pending|approved|rejected|executing|executed|failed|expired)$"), x_actor_id: str = Depends(require_actor_id), db: Session = Depends(get_db)):
    require_workspace_membership(db, workspace_id, x_actor_id)
    query = select(ActionApproval).where(ActionApproval.workspace_id == workspace_id)
    if status: query = query.where(ActionApproval.status == status)
    rows = db.scalars(query.order_by(ActionApproval.created_at.desc()).limit(200)).all()
    return [{"id": a.id, "provider": a.provider, "action": a.action, "status": a.status, "payload": a.payload, "payload_hash": a.payload_hash, "requested_by": a.requested_by, "approved_by": a.approved_by, "expires_at": a.expires_at, "executed_at": a.executed_at, "failure_code": a.failure_code, "delivery_status": a.delivery_status, "delivery_updated_at": a.delivery_updated_at, "provider_message_id": a.provider_message_id} for a in rows]

@router.post("/{approval_id}/decision")
def decide(approval_id: str, workspace_id: str, decision: str = Query(pattern="^(approve|reject)$"), x_actor_id: str = Depends(require_actor_id), db: Session = Depends(get_db)):
    member = require_workspace_membership(db, workspace_id, x_actor_id)
    if member.role not in {"owner", "admin"}: raise HTTPException(403, "Only workspace owners or admins can decide approvals")
    item = db.scalar(select(ActionApproval).where(ActionApproval.id == approval_id, ActionApproval.workspace_id == workspace_id).with_for_update())
    if not item: raise HTTPException(404, "Approval not found")
    if item.status != "pending": raise HTTPException(409, "Approval is no longer pending")
    now = datetime.now(timezone.utc)
    expires = item.expires_at if item.expires_at.tzinfo else item.expires_at.replace(tzinfo=timezone.utc)
    if expires <= now: item.status = "expired"; db.commit(); raise HTTPException(410, "Approval expired")
    item.status = "approved" if decision == "approve" else "rejected"
    item.approved_by = x_actor_id
    _audit(db, workspace_id, x_actor_id, "action.approved" if decision == "approve" else "action.rejected", item.id, {"payload_hash": item.payload_hash})
    notify_workspace(db, workspace_id, "approvals", "Approval approved" if decision == "approve" else "Approval rejected", f"A {item.provider} action was {decision}d.", f"approval:{item.id}:{decision}", "approval", item.id, {"provider": item.provider})
    db.commit(); return {"id": item.id, "status": item.status, "payload_hash": item.payload_hash}

@router.post("/{approval_id}/execute")
async def execute(approval_id: str, workspace_id: str, x_actor_id: str = Depends(require_actor_id), db: Session = Depends(get_db)):
    member = require_workspace_membership(db, workspace_id, x_actor_id)
    if member.role not in {"owner", "admin"}: raise HTTPException(403, "Only workspace owners or admins can execute approved actions")
    item = db.scalar(select(ActionApproval).where(ActionApproval.id == approval_id, ActionApproval.workspace_id == workspace_id).with_for_update())
    if not item: raise HTTPException(404, "Approval not found")
    if item.status == "executed": return {"id": item.id, "status": "executed", "delivery_status": item.delivery_status, "provider_result": item.provider_result}
    if item.status != "approved": raise HTTPException(409, f"Approval status is {item.status}; execution requires approved")
    expires = item.expires_at if item.expires_at.tzinfo else item.expires_at.replace(tzinfo=timezone.utc)
    if expires <= datetime.now(timezone.utc): item.status = "expired"; db.commit(); raise HTTPException(410, "Approval expired")
    if _hash(item.payload) != item.payload_hash: item.status = "failed"; item.failure_code = "payload_integrity"; db.commit(); raise HTTPException(409, "Approved payload integrity check failed")
    account = db.scalar(select(ConnectedAccount).where(ConnectedAccount.id == item.connected_account_id, ConnectedAccount.workspace_id == workspace_id, ConnectedAccount.status == "connected"))
    if not account or account.provider != item.provider or not account.credentials_ciphertext: raise HTTPException(409, "Approved connected account is no longer available")
    # Claim before the external call. A timeout is marked ambiguous/failed and never blindly retried.
    item.status = "executing"; item.delivery_status = "sending"; item.delivery_updated_at = datetime.now(timezone.utc); db.commit()
    try:
        if item.action == "gmail_send":
            from app.api.routes.connections import _gmail_tokens
            tokens = await _gmail_tokens(account, db); gmail_options = {"thread_id": item.payload.get("thread_id"), "in_reply_to": item.payload.get("in_reply_to"), "references": item.payload.get("references")}
            if item.payload.get("attachments") is not None: gmail_options["attachments"] = item.payload["attachments"]
            result = await providers.gmail_send(tokens["access_token"], item.payload["to"], item.payload["subject"], item.payload["body"], **gmail_options)
        elif item.action == "telegram_send":
            result = await providers.telegram_send(decrypt_secret(account.credentials_ciphertext), item.payload["chat_id"], item.payload["text"])
        elif item.action == "whatsapp_send":
            result = await providers.whatsapp_send(account.provider_account_id, decrypt_secret(account.credentials_ciphertext), item.payload["to"], item.payload["text"])
        else:
            from app.api.routes.connections import send_meta_conversation_reply
            result = await send_meta_conversation_reply(db, account, item.payload["conversation_id"], item.payload["text"])
        item.status = "executed"; item.delivery_status = "sent"; item.delivery_updated_at = datetime.now(timezone.utc); item.executed_at = datetime.now(timezone.utc); item.provider_result = result
        if isinstance(result, dict):
            provider_id = result.get("id") or result.get("message_id")
            if not provider_id and isinstance(result.get("messages"), list) and result["messages"] and isinstance(result["messages"][0], dict):
                provider_id = result["messages"][0].get("id")
            if isinstance(provider_id, (str, int)) and str(provider_id).strip(): item.provider_message_id = str(provider_id)[:255]
        _audit(db, workspace_id, x_actor_id, "action.executed", item.id, {"provider": item.provider, "action": item.action})
        notify_workspace(db, workspace_id, "delivery", "Message sent", f"RANI sent a message through {item.provider}.", f"approval:{item.id}:sent", "approval", item.id, {"provider": item.provider, "delivery_status": "sent"})
        db.commit(); return {"id": item.id, "status": "executed", "delivery_status": item.delivery_status, "provider_message_id": item.provider_message_id, "provider_result": result}
    except HTTPException as exc:
        db.rollback()
        failed = db.scalar(select(ActionApproval).where(ActionApproval.id == approval_id, ActionApproval.workspace_id == workspace_id))
        if failed and failed.status == "executing":
            failed.status = "failed"
            failed.failure_code = "precondition_failed" if exc.status_code in {404, 409} else "provider_result_unknown"
            failed.delivery_status = "failed" if exc.status_code in {404, 409} else "uncertain"
            failed.delivery_updated_at = datetime.now(timezone.utc)
            _audit(db, workspace_id, x_actor_id, "action.execution_failed", failed.id, {"provider": failed.provider, "status_code": exc.status_code})
            notify_workspace(db, workspace_id, "delivery", "Message delivery needs attention", f"A {failed.provider} send ended with status {failed.delivery_status}.", f"approval:{failed.id}:{failed.delivery_status}", "approval", failed.id, {"provider": failed.provider, "delivery_status": failed.delivery_status})
            db.commit()
        raise
    except Exception as exc:
        db.rollback()
        failed = db.scalar(select(ActionApproval).where(ActionApproval.id == approval_id, ActionApproval.workspace_id == workspace_id))
        if failed and failed.status == "executing": failed.status = "failed"; failed.failure_code = "provider_result_unknown"; failed.delivery_status = "uncertain"; failed.delivery_updated_at = datetime.now(timezone.utc); _audit(db, workspace_id, x_actor_id, "action.execution_ambiguous", failed.id, {"provider": failed.provider}); notify_workspace(db, workspace_id, "delivery", "Message delivery uncertain", f"The {failed.provider} provider result could not be verified. Do not retry blindly.", f"approval:{failed.id}:uncertain", "approval", failed.id, {"provider": failed.provider, "delivery_status": "uncertain"}); db.commit()
        raise HTTPException(502, "Provider execution result is uncertain; this approval is not retryable to prevent duplicate sends") from exc
