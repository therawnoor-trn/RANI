from datetime import datetime, timezone
from sqlalchemy import String, DateTime, ForeignKey, Text, Index
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base

def utcnow():
    return datetime.now(timezone.utc)

class PersonalAgentProfile(Base):
    __tablename__ = "personal_agent_profiles"
    __table_args__ = (Index("ix_personal_agent_owner_workspace", "owner_id", "workspace_id"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    relationship_label: Mapped[str] = mapped_column(String(64), nullable=False)
    context_ciphertext: Mapped[str] = mapped_column(Text, nullable=False)
    boundaries_ciphertext: Mapped[str] = mapped_column(Text, nullable=False, default="")
    reply_style: Mapped[str] = mapped_column(String(64), nullable=False, default="My natural style")
    autonomy_mode: Mapped[str] = mapped_column(String(32), nullable=False, default="draft_only")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
