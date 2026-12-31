"""Store encrypted provider credentials and non-secret provider metadata."""
from alembic import op
import sqlalchemy as sa

revision = "0002_connection_credentials"
down_revision = "0001_identity_accounts"
branch_labels = None
depends_on = None

def upgrade():
    op.add_column("connected_accounts", sa.Column("credentials_ciphertext", sa.Text(), nullable=True))
    op.add_column("connected_accounts", sa.Column("provider_metadata", sa.JSON(), nullable=False, server_default=sa.text("'{}'")))

def downgrade():
    op.drop_column("connected_accounts", "provider_metadata")
    op.drop_column("connected_accounts", "credentials_ciphertext")
