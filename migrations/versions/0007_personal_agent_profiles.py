"""Add paid Personal plan entitlement and encrypted Personal Agent profiles."""
from alembic import op
import sqlalchemy as sa
revision = "0007_personal_agent_profiles"
down_revision = "0006_user_sessions"
branch_labels = None
depends_on = None

def upgrade():
    op.add_column("workspaces", sa.Column("plan_code", sa.String(length=40), nullable=False, server_default="free"))
    op.add_column("workspaces", sa.Column("subscription_status", sa.String(length=24), nullable=False, server_default="inactive"))
    op.create_table("personal_agent_profiles",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("owner_id", sa.String(length=36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("relationship_label", sa.String(length=64), nullable=False),
        sa.Column("context_ciphertext", sa.Text(), nullable=False),
        sa.Column("boundaries_ciphertext", sa.Text(), nullable=False),
        sa.Column("reply_style", sa.String(length=64), nullable=False),
        sa.Column("autonomy_mode", sa.String(length=32), nullable=False, server_default="draft_only"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_personal_agent_profiles_workspace_id", "personal_agent_profiles", ["workspace_id"])
    op.create_index("ix_personal_agent_profiles_owner_id", "personal_agent_profiles", ["owner_id"])
    op.create_index("ix_personal_agent_owner_workspace", "personal_agent_profiles", ["owner_id", "workspace_id"])

def downgrade():
    op.drop_table("personal_agent_profiles")
    op.drop_column("workspaces", "subscription_status")
    op.drop_column("workspaces", "plan_code")
