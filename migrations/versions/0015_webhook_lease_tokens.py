"""Fence webhook workers with per-claim lease ownership tokens."""
from alembic import op
import sqlalchemy as sa

revision = "0015_webhook_lease_tokens"
down_revision = "0014_webhook_claim_indexes"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("inbound_events", sa.Column("lease_token", sa.String(length=36), nullable=True))


def downgrade():
    op.drop_column("inbound_events", "lease_token")
