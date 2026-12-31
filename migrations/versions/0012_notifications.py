"""Add workspace-scoped in-app notifications and per-user preferences."""
from alembic import op
import sqlalchemy as sa

revision = "0012_notifications"
down_revision = "0011_durable_webhook_queue"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("notifications",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("recipient_user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("category", sa.String(40), nullable=False), sa.Column("title", sa.String(160), nullable=False),
        sa.Column("body", sa.String(500), nullable=False, server_default=""),
        sa.Column("target_type", sa.String(40)), sa.Column("target_id", sa.String(255)),
        sa.Column("dedupe_key", sa.String(255), nullable=False),
        sa.Column("metadata_json", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("read_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("recipient_user_id", "dedupe_key", name="uq_notification_recipient_dedupe"))
    op.create_index("ix_notifications_workspace_id", "notifications", ["workspace_id"])
    op.create_index("ix_notifications_recipient_user_id", "notifications", ["recipient_user_id"])
    op.create_index("ix_notifications_category", "notifications", ["category"])
    op.create_index("ix_notifications_created_at", "notifications", ["created_at"])
    op.create_table("notification_preferences",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("categories", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "user_id", name="uq_notification_preference_workspace_user"))
    op.create_index("ix_notification_preferences_workspace_id", "notification_preferences", ["workspace_id"])
    op.create_index("ix_notification_preferences_user_id", "notification_preferences", ["user_id"])

def downgrade():
    op.drop_index("ix_notification_preferences_user_id", table_name="notification_preferences")
    op.drop_index("ix_notification_preferences_workspace_id", table_name="notification_preferences")
    op.drop_table("notification_preferences")
    for name in ("created_at", "category", "recipient_user_id", "workspace_id"):
        op.drop_index(f"ix_notifications_{name}", table_name="notifications")
    op.drop_table("notifications")
