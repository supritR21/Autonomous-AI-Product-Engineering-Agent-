"""Platform foundation."""
from alembic import op
import sqlalchemy as sa

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("organisations", sa.Column("id", sa.Integer(), primary_key=True), sa.Column("name", sa.String(120), nullable=False, unique=True))
    op.create_table("memberships", sa.Column("id", sa.Integer(), primary_key=True), sa.Column("organisation_id", sa.Integer(), sa.ForeignKey("organisations.id"), nullable=False), sa.Column("user_id", sa.String(120), nullable=False), sa.Column("role", sa.String(30), nullable=False), sa.UniqueConstraint("organisation_id", "user_id"))


def downgrade():
    op.drop_table("memberships")
    op.drop_table("organisations")
