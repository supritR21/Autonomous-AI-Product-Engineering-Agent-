"""Persistent application activity for investigation."""
from alembic import op
import sqlalchemy as sa

revision = "0002_application_logs"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("application_logs", sa.Column("id", sa.Integer(), primary_key=True),
                    sa.Column("event", sa.String(80), nullable=False),
                    sa.Column("details", sa.JSON(), nullable=False),
                    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))


def downgrade():
    op.drop_table("application_logs")
