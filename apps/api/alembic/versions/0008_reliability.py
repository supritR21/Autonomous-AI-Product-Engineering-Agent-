"""Ownership, follow-ups, observability and measured evaluations."""
from alembic import op
import sqlalchemy as sa

revision = "0008_reliability"
down_revision = "0007_product_knowledge"
branch_labels = None
depends_on = None


def upgrade():
    for name, type_ in [("assignee_id", sa.String(120)), ("confirmed_by", sa.String(120)),
                        ("confirmed_at", sa.DateTime(timezone=True)),
                        ("reopened_at", sa.DateTime(timezone=True))]:
        op.add_column("issues", sa.Column(name, type_))
    for name, type_ in [("pr_number", sa.Integer()), ("pr_state", sa.String(30)),
                        ("merged_at", sa.DateTime(timezone=True)),
                        ("deployed_at", sa.DateTime(timezone=True)),
                        ("deployment_reference", sa.String(500))]:
        op.add_column("engineering_proposals", sa.Column(name, type_))
    op.add_column("engineering_tickets", sa.Column("assignee_id", sa.String(120)))
    op.add_column("engineering_tickets", sa.Column("blocked_reason", sa.Text()))
    op.create_table("followups",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("organisation_id", sa.Integer(), sa.ForeignKey("organisations.id"), nullable=False),
        sa.Column("issue_id", sa.String(36), sa.ForeignKey("issues.id"), nullable=False),
        sa.Column("kind", sa.String(40), nullable=False),
        sa.Column("resource_id", sa.String(100), nullable=False),
        sa.Column("recipient_id", sa.String(120)),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_sent_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("organisation_id", "kind", "resource_id"))
    op.create_index("ix_followups_organisation_id", "followups", ["organisation_id"])
    op.create_index("ix_followups_issue_id", "followups", ["issue_id"])
    op.create_table("model_calls",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("organisation_id", sa.Integer(), sa.ForeignKey("organisations.id"), nullable=False),
        sa.Column("issue_id", sa.String(36), sa.ForeignKey("issues.id"), nullable=False),
        sa.Column("run_id", sa.String(36), sa.ForeignKey("workflow_runs.id")),
        sa.Column("phase", sa.String(40), nullable=False),
        sa.Column("provider", sa.String(30), nullable=False),
        sa.Column("model_id", sa.String(200), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("input_tokens", sa.Integer()), sa.Column("output_tokens", sa.Integer()),
        sa.Column("estimated_cost_usd", sa.Float()),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
        sa.Column("error_type", sa.String(100)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_model_calls_organisation_id", "model_calls", ["organisation_id"])
    op.create_index("ix_model_calls_issue_id", "model_calls", ["issue_id"])
    op.create_table("evaluation_runs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("organisation_id", sa.Integer(), sa.ForeignKey("organisations.id"), nullable=False),
        sa.Column("requested_by", sa.String(120), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("case_count", sa.Integer(), nullable=False),
        sa.Column("passed_count", sa.Integer(), nullable=False),
        sa.Column("failed_count", sa.Integer(), nullable=False),
        sa.Column("blocked_count", sa.Integer(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("error", sa.Text()))
    op.create_index("ix_evaluation_runs_organisation_id", "evaluation_runs", ["organisation_id"])
    op.create_table("evaluation_results",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("run_id", sa.String(36), sa.ForeignKey("evaluation_runs.id"), nullable=False),
        sa.Column("organisation_id", sa.Integer(), sa.ForeignKey("organisations.id"), nullable=False),
        sa.Column("case_id", sa.String(80), nullable=False),
        sa.Column("category", sa.String(60), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("actual", sa.JSON(), nullable=False),
        sa.Column("reason", sa.Text()),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_evaluation_results_run_id", "evaluation_results", ["run_id"])
    op.create_index("ix_evaluation_results_organisation_id", "evaluation_results", ["organisation_id"])


def downgrade():
    for table, indexes in [("evaluation_results", ["run_id", "organisation_id"]),
                           ("evaluation_runs", ["organisation_id"]),
                           ("model_calls", ["organisation_id", "issue_id"]),
                           ("followups", ["organisation_id", "issue_id"])]:
        for column in indexes:
            op.drop_index(f"ix_{table}_{column}", table_name=table)
        op.drop_table(table)
    for name in ["assignee_id", "confirmed_by", "confirmed_at", "reopened_at"]:
        op.drop_column("issues", name)
    for name in ["pr_number", "pr_state", "merged_at", "deployed_at", "deployment_reference"]:
        op.drop_column("engineering_proposals", name)
    for name in ["assignee_id", "blocked_reason"]:
        op.drop_column("engineering_tickets", name)
