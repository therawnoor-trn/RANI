"""Persist normalized inbound provider webhook events."""
from alembic import op
import sqlalchemy as sa
revision = "0003_inbound_events"
down_revision = "0002_connection_credentials"
branch_labels = None
depends_on = None
def upgrade():
    op.create_table("inbound_events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("connected_account_id", sa.String(36), sa.ForeignKey("connected_accounts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("provider", sa.String(40), nullable=False),
        sa.Column("provider_event_id", sa.String(255), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("connected_account_id", "provider_event_id", name="uq_inbound_account_event"))
    op.create_index("ix_inbound_events_workspace_id", "inbound_events", ["workspace_id"])
    op.create_index("ix_inbound_events_connected_account_id", "inbound_events", ["connected_account_id"])
    op.create_index("ix_inbound_events_provider", "inbound_events", ["provider"])
def downgrade():
    op.drop_table("inbound_events")
