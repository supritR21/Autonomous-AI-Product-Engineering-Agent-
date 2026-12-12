"""Engineering proposals and exact-patch approvals."""
from alembic import op
import sqlalchemy as sa

revision = "0006_engineering"
down_revision = "0005_root_cause"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("engineering_proposals",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("organisation_id", sa.Integer(), sa.ForeignKey("organisations.id"), nullable=False),
        sa.Column("issue_id", sa.String(36), sa.ForeignKey("issues.id"), nullable=False),
        sa.Column("parent_id", sa.String(36), sa.ForeignKey("engineering_proposals.id")),
        sa.Column("repository", sa.String(200), nullable=False),
        sa.Column("source_prefix", sa.String(200), nullable=False),
        sa.Column("base_ref", sa.String(100), nullable=False),
        sa.Column("base_commit", sa.String(100), nullable=False),
        sa.Column("snapshot_hash", sa.String(64), nullable=False),
        sa.Column("source_files", sa.JSON(), nullable=False),
        sa.Column("patch", sa.JSON(), nullable=False),
        sa.Column("patch_hash", sa.String(64), nullable=False),
        sa.Column("evidence_ids", sa.JSON(), nullable=False),
        sa.Column("target_test", sa.String(100), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("status", sa.String(40), nullable=False),
        sa.Column("attempt_number", sa.Integer(), nullable=False),
        sa.Column("runner_result", sa.JSON()), sa.Column("diff", sa.Text()),
        sa.Column("branch", sa.String(120)), sa.Column("pr_url", sa.String(500)),
        sa.Column("error", sa.Text()), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_engineering_proposals_organisation_id", "engineering_proposals", ["organisation_id"])
    op.create_index("ix_engineering_proposals_issue_id", "engineering_proposals", ["issue_id"])
    op.create_table("patch_approvals",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("proposal_id", sa.String(36), sa.ForeignKey("engineering_proposals.id"), nullable=False),
        sa.Column("organisation_id", sa.Integer(), sa.ForeignKey("organisations.id"), nullable=False),
        sa.Column("actor_id", sa.String(120), nullable=False),
        sa.Column("stage", sa.String(30), nullable=False), sa.Column("decision", sa.String(20), nullable=False),
        sa.Column("repository", sa.String(200), nullable=False),
        sa.Column("source_prefix", sa.String(200), nullable=False),
        sa.Column("base_commit", sa.String(100), nullable=False),
        sa.Column("patch_hash", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_patch_approvals_proposal_id", "patch_approvals", ["proposal_id"])


def downgrade():
    op.drop_index("ix_patch_approvals_proposal_id", table_name="patch_approvals")
    op.drop_table("patch_approvals")
    op.drop_index("ix_engineering_proposals_issue_id", table_name="engineering_proposals")
    op.drop_index("ix_engineering_proposals_organisation_id", table_name="engineering_proposals")
    op.drop_table("engineering_proposals")
