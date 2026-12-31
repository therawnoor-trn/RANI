"""Track delivery state and provider message identifiers for approvals."""
from alembic import op
import sqlalchemy as sa

revision = "0010_approval_delivery_state"
down_revision = "0009_provider_oauth_transactions"
branch_labels = None
depends_on = None

def upgrade():
    op.add_column("action_approvals", sa.Column("delivery_status", sa.String(20), nullable=False, server_default="queued"))
    op.add_column("action_approvals", sa.Column("delivery_updated_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("action_approvals", sa.Column("provider_message_id", sa.String(255), nullable=True))
    op.create_index("ix_action_approvals_delivery_status", "action_approvals", ["delivery_status"])

def downgrade():
    op.drop_index("ix_action_approvals_delivery_status", table_name="action_approvals")
    op.drop_column("action_approvals", "provider_message_id")
    op.drop_column("action_approvals", "delivery_updated_at")
    op.drop_column("action_approvals", "delivery_status")
