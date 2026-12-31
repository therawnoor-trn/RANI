"""Add durable processing and bounded retry state to inbound webhook events."""
from alembic import op
import sqlalchemy as sa

revision = "0011_durable_webhook_queue"
down_revision = "0010_approval_delivery_state"
branch_labels = None
depends_on = None

def upgrade():
    op.add_column("inbound_events", sa.Column("processing_status", sa.String(20), nullable=False, server_default="pending"))
    op.add_column("inbound_events", sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("inbound_events", sa.Column("available_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("inbound_events", sa.Column("locked_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("inbound_events", sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("inbound_events", sa.Column("last_error", sa.String(500), nullable=True))
    op.create_index("ix_inbound_events_processing_status", "inbound_events", ["processing_status"])
    op.create_index("ix_inbound_events_available_at", "inbound_events", ["available_at"])
    op.execute("UPDATE inbound_events SET available_at = received_at WHERE available_at IS NULL")

def downgrade():
    op.drop_index("ix_inbound_events_available_at", table_name="inbound_events")
    op.drop_index("ix_inbound_events_processing_status", table_name="inbound_events")
    for column in ("last_error", "processed_at", "locked_at", "available_at", "attempt_count", "processing_status"):
        op.drop_column("inbound_events", column)
