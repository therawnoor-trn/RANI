"""Persist worker heartbeats for operational health monitoring."""
from alembic import op
import sqlalchemy as sa

revision = "0013_worker_heartbeats"
down_revision = "0012_notifications"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("worker_heartbeats",
        sa.Column("instance_id", sa.String(160), primary_key=True),
        sa.Column("service_name", sa.String(80), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("metadata_json", sa.JSON(), nullable=False, server_default="{}"))
    op.create_index("ix_worker_heartbeats_service_name", "worker_heartbeats", ["service_name"])
    op.create_index("ix_worker_heartbeats_last_seen_at", "worker_heartbeats", ["last_seen_at"])

def downgrade():
    op.drop_index("ix_worker_heartbeats_last_seen_at", table_name="worker_heartbeats")
    op.drop_index("ix_worker_heartbeats_service_name", table_name="worker_heartbeats")
    op.drop_table("worker_heartbeats")
