"""Add durable, payload-bound action approvals."""
from alembic import op
import sqlalchemy as sa
revision = "0005_action_approvals"
down_revision = "0004_conversations_messages"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("action_approvals",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("connected_account_id", sa.String(36), sa.ForeignKey("connected_accounts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("provider", sa.String(40), nullable=False), sa.Column("action", sa.String(40), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False), sa.Column("payload_hash", sa.String(64), nullable=False),
        sa.Column("requested_by", sa.String(36), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("approved_by", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("status", sa.String(20), nullable=False), sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("executed_at", sa.DateTime(timezone=True)), sa.Column("provider_result", sa.JSON()),
        sa.Column("failure_code", sa.String(80)), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))
    for col in ("workspace_id", "connected_account_id", "provider", "status"):
        op.create_index(f"ix_action_approvals_{col}", "action_approvals", [col])

def downgrade():
    op.drop_table("action_approvals")
