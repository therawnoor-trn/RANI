"""Add shared database-backed login throttling buckets."""
from alembic import op
import sqlalchemy as sa

revision = "0018_auth_login_attempts"
down_revision = "0017_account_verification_tokens"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table(
        "auth_login_attempts",
        sa.Column("bucket_hash", sa.String(length=64), primary_key=True),
        sa.Column("window_started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
    )
    op.create_index("ix_auth_login_attempts_window_started_at", "auth_login_attempts", ["window_started_at"])

def downgrade():
    op.drop_index("ix_auth_login_attempts_window_started_at", table_name="auth_login_attempts")
    op.drop_table("auth_login_attempts")
