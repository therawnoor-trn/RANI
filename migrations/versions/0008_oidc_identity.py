"""Add provider-neutral OIDC identities and short-lived login transactions."""
from alembic import op
import sqlalchemy as sa
revision = "0008_oidc_identity"
down_revision = "0007_personal_agent_profiles"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("oidc_identities",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("issuer", sa.String(512), nullable=False),
        sa.Column("subject", sa.String(255), nullable=False),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("issuer", "subject", name="uq_oidc_issuer_subject"))
    op.create_index("ix_oidc_identities_user_id", "oidc_identities", ["user_id"])
    op.create_table("oidc_login_transactions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("state_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("nonce", sa.String(128), nullable=False),
        sa.Column("browser_binding_hash", sa.String(64), nullable=False),
        sa.Column("code_verifier", sa.String(128), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_oidc_login_transactions_expires_at", "oidc_login_transactions", ["expires_at"])

def downgrade():
    op.drop_table("oidc_login_transactions")
    op.drop_table("oidc_identities")
