"""Add partial indexes for durable webhook queue claims."""
from alembic import op
import sqlalchemy as sa

revision = "0014_webhook_claim_indexes"
down_revision = "0013_worker_heartbeats"
branch_labels = None
depends_on = None

def upgrade():
    op.create_index(
        "ix_inbound_events_pending_claim", "inbound_events",
        ["workspace_id", "available_at", "received_at"],
        postgresql_where=sa.text("processing_status = 'pending'"),
        sqlite_where=sa.text("processing_status = 'pending'"),
    )
    op.create_index(
        "ix_inbound_events_stale_claim", "inbound_events",
        ["workspace_id", "locked_at", "received_at"],
        postgresql_where=sa.text("processing_status = 'processing'"),
        sqlite_where=sa.text("processing_status = 'processing'"),
    )

def downgrade():
    op.drop_index("ix_inbound_events_stale_claim", table_name="inbound_events")
    op.drop_index("ix_inbound_events_pending_claim", table_name="inbound_events")
