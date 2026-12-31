"""Add workspace-scoped normalized conversations and messages."""
from alembic import op
import sqlalchemy as sa
revision = "0004_conversations_messages"
down_revision = "0003_inbound_events"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("conversations",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("connected_account_id", sa.String(36), sa.ForeignKey("connected_accounts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("provider", sa.String(40), nullable=False), sa.Column("provider_thread_id", sa.String(255), nullable=False),
        sa.Column("participant_id", sa.String(255), nullable=False), sa.Column("participant_name", sa.String(255)),
        sa.Column("last_message_at", sa.DateTime(timezone=True), nullable=False), sa.Column("last_message_preview", sa.String(500)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("connected_account_id", "provider_thread_id", name="uq_conversation_account_thread"))
    for col in ("workspace_id", "connected_account_id", "provider", "participant_id", "last_message_at"):
        op.create_index(f"ix_conversations_{col}", "conversations", [col])
    op.create_table("messages",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("conversation_id", sa.String(36), sa.ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("connected_account_id", sa.String(36), sa.ForeignKey("connected_accounts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("provider", sa.String(40), nullable=False), sa.Column("provider_message_id", sa.String(255), nullable=False),
        sa.Column("direction", sa.String(12), nullable=False), sa.Column("sender_id", sa.String(255), nullable=False),
        sa.Column("sender_name", sa.String(255)), sa.Column("body", sa.Text(), nullable=False),
        sa.Column("content_type", sa.String(40), nullable=False), sa.Column("provider_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("raw_metadata", sa.JSON(), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("connected_account_id", "provider_message_id", name="uq_message_account_provider_id"))
    for col in ("workspace_id", "conversation_id", "connected_account_id", "provider"):
        op.create_index(f"ix_messages_{col}", "messages", [col])
    op.create_index("ix_messages_conversation_created", "messages", ["conversation_id", "created_at"])

def downgrade():
    op.drop_table("messages")
    op.drop_table("conversations")
