from datetime import datetime, timezone
from sqlalchemy import String, DateTime, JSON
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base

class WorkerHeartbeat(Base):
    __tablename__ = "worker_heartbeats"
    instance_id: Mapped[str] = mapped_column(String(160), primary_key=True)
    service_name: Mapped[str] = mapped_column(String(80), index=True)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True)
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict)
