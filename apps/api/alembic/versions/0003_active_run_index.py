"""Prevent simultaneous active runs for one issue."""
from alembic import op
import sqlalchemy as sa

revision = "0003_active_run_index"
down_revision = "0002_issues"
branch_labels = None
depends_on = None


def upgrade():
    op.create_index("uq_workflow_runs_active_issue", "workflow_runs", ["issue_id"], unique=True,
                    postgresql_where=sa.text("status IN ('pending', 'running')"),
                    sqlite_where=sa.text("status IN ('pending', 'running')"))


def downgrade():
    op.drop_index("uq_workflow_runs_active_issue", table_name="workflow_runs")
