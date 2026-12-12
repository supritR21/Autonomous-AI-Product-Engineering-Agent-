"""Evidence, hypotheses, tool executions, and audit events."""
from alembic import op
import sqlalchemy as sa

revision = "0004_investigation"
down_revision = "0003_active_run_index"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("tool_executions", sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("organisation_id", sa.Integer(), sa.ForeignKey("organisations.id"), nullable=False),
        sa.Column("issue_id", sa.String(36), sa.ForeignKey("issues.id"), nullable=False),
        sa.Column("run_id", sa.String(36), sa.ForeignKey("workflow_runs.id")),
        sa.Column("actor_id", sa.String(120), nullable=False),
        sa.Column("tool_name", sa.String(60), nullable=False),
        sa.Column("arguments", sa.JSON(), nullable=False), sa.Column("result", sa.JSON()),
        sa.Column("status", sa.String(30), nullable=False), sa.Column("error_code", sa.String(60)),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_tool_executions_organisation_id", "tool_executions", ["organisation_id"])
    op.create_index("ix_tool_executions_issue_id", "tool_executions", ["issue_id"])
    op.create_table("evidence", sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("organisation_id", sa.Integer(), sa.ForeignKey("organisations.id"), nullable=False),
        sa.Column("issue_id", sa.String(36), sa.ForeignKey("issues.id"), nullable=False),
        sa.Column("execution_id", sa.String(36), sa.ForeignKey("tool_executions.id"), nullable=False),
        sa.Column("source_type", sa.String(60), nullable=False), sa.Column("source_ref", sa.String(500), nullable=False),
        sa.Column("content", sa.JSON(), nullable=False), sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_evidence_organisation_id", "evidence", ["organisation_id"])
    op.create_index("ix_evidence_issue_id", "evidence", ["issue_id"])
    op.create_table("hypotheses", sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("organisation_id", sa.Integer(), sa.ForeignKey("organisations.id"), nullable=False),
        sa.Column("issue_id", sa.String(36), sa.ForeignKey("issues.id"), nullable=False),
        sa.Column("description", sa.Text(), nullable=False), sa.Column("status", sa.String(30), nullable=False),
        sa.Column("evidence_ids", sa.JSON(), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_hypotheses_organisation_id", "hypotheses", ["organisation_id"])
    op.create_index("ix_hypotheses_issue_id", "hypotheses", ["issue_id"])
    op.create_table("audit_events", sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("organisation_id", sa.Integer(), sa.ForeignKey("organisations.id"), nullable=False),
        sa.Column("issue_id", sa.String(36), sa.ForeignKey("issues.id")),
        sa.Column("actor_id", sa.String(120), nullable=False), sa.Column("action", sa.String(100), nullable=False),
        sa.Column("outcome", sa.String(30), nullable=False), sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_audit_events_organisation_id", "audit_events", ["organisation_id"])


def downgrade():
    for table, indexes in [("audit_events", ["organisation_id"]), ("hypotheses", ["organisation_id", "issue_id"]),
                           ("evidence", ["organisation_id", "issue_id"]),
                           ("tool_executions", ["organisation_id", "issue_id"])]:
        for column in indexes:
            op.drop_index(f"ix_{table}_{column}", table_name=table)
        op.drop_table(table)
