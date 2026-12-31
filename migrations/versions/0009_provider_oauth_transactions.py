"""Add one-time workspace-bound provider OAuth transactions."""
from alembic import op
import sqlalchemy as sa
revision = "0009_provider_oauth_transactions"
down_revision = "0008_oidc_identity"
branch_labels = None
depends_on = None
def upgrade():
    op.create_table("provider_oauth_transactions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("state_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("actor_id", sa.String(36), nullable=False),
        sa.Column("provider", sa.String(40), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_provider_oauth_transactions_workspace_id", "provider_oauth_transactions", ["workspace_id"])
    op.create_index("ix_provider_oauth_transactions_expires_at", "provider_oauth_transactions", ["expires_at"])
def downgrade():
    op.drop_table("provider_oauth_transactions")
