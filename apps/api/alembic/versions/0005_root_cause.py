"""Persist investigated root cause separately from issue description."""
from alembic import op
import sqlalchemy as sa

revision = "0005_root_cause"
down_revision = "0004_investigation"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("issues", sa.Column("root_cause", sa.Text()))


def downgrade():
    op.drop_column("issues", "root_cause")
