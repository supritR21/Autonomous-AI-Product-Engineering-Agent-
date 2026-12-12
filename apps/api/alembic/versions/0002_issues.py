"""Issue conversations and durable workflow records."""
from alembic import op
import sqlalchemy as sa

revision = "0002_issues"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("issues", sa.Column("id", sa.String(36), primary_key=True), sa.Column("organisation_id", sa.Integer(), sa.ForeignKey("organisations.id"), nullable=False), sa.Column("title", sa.String(200), nullable=False), sa.Column("description", sa.Text(), nullable=False), sa.Column("status", sa.String(40), nullable=False), sa.Column("classification", sa.String(40)), sa.Column("created_by", sa.String(120), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_issues_organisation_id", "issues", ["organisation_id"])
    op.create_table("messages", sa.Column("id", sa.String(36), primary_key=True), sa.Column("issue_id", sa.String(36), sa.ForeignKey("issues.id"), nullable=False), sa.Column("sender_id", sa.String(120), nullable=False), sa.Column("role", sa.String(20), nullable=False), sa.Column("content", sa.Text(), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_messages_issue_id", "messages", ["issue_id"])
    op.create_table("classifications", sa.Column("id", sa.String(36), primary_key=True), sa.Column("issue_id", sa.String(36), sa.ForeignKey("issues.id"), nullable=False), sa.Column("category", sa.String(40), nullable=False), sa.Column("confidence", sa.Float(), nullable=False), sa.Column("justification", sa.Text(), nullable=False), sa.Column("evidence_ids", sa.JSON(), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_classifications_issue_id", "classifications", ["issue_id"])
    op.create_table("workflow_runs", sa.Column("id", sa.String(36), primary_key=True), sa.Column("issue_id", sa.String(36), sa.ForeignKey("issues.id"), nullable=False), sa.Column("status", sa.String(30), nullable=False), sa.Column("thread_id", sa.String(36), nullable=False), sa.Column("error", sa.Text()), sa.Column("started_at", sa.DateTime(timezone=True)), sa.Column("finished_at", sa.DateTime(timezone=True)))
    op.create_index("ix_workflow_runs_issue_id", "workflow_runs", ["issue_id"])
    op.create_table("activity_events", sa.Column("id", sa.Integer(), primary_key=True), sa.Column("issue_id", sa.String(36), sa.ForeignKey("issues.id"), nullable=False), sa.Column("run_id", sa.String(36), sa.ForeignKey("workflow_runs.id"), nullable=False), sa.Column("kind", sa.String(40), nullable=False), sa.Column("payload", sa.JSON(), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_activity_events_issue_id", "activity_events", ["issue_id"])


def downgrade():
    for table in ("activity_events", "workflow_runs", "classifications", "messages", "issues"):
        op.drop_index(f"ix_{table}_issue_id" if table != "issues" else "ix_issues_organisation_id", table_name=table)
        op.drop_table(table)
