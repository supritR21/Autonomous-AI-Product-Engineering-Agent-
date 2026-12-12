"""Immutable product records, approvals, tickets and pgvector knowledge."""
from alembic import op
import sqlalchemy as sa

revision = "0007_product_knowledge"
down_revision = "0006_engineering"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("stakeholder_requirements",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("organisation_id", sa.Integer(), sa.ForeignKey("organisations.id"), nullable=False),
        sa.Column("issue_id", sa.String(36), sa.ForeignKey("issues.id"), nullable=False),
        sa.Column("stakeholder_id", sa.String(120), nullable=False),
        sa.Column("source_message_id", sa.String(36), sa.ForeignKey("messages.id")),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("supersedes_id", sa.String(36), sa.ForeignKey("stakeholder_requirements.id")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("issue_id", "source_message_id"))
    op.create_index("ix_stakeholder_requirements_organisation_id", "stakeholder_requirements", ["organisation_id"])
    op.create_index("ix_stakeholder_requirements_issue_id", "stakeholder_requirements", ["issue_id"])
    op.create_table("requirement_conflicts",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("organisation_id", sa.Integer(), sa.ForeignKey("organisations.id"), nullable=False),
        sa.Column("issue_id", sa.String(36), sa.ForeignKey("issues.id"), nullable=False),
        sa.Column("requirement_ids", sa.JSON(), nullable=False),
        sa.Column("policy_record_ids", sa.JSON(), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("decision", sa.Text()), sa.Column("decision_requirement_ids", sa.JSON()),
        sa.Column("decided_by", sa.String(120)),
        sa.Column("decided_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_requirement_conflicts_organisation_id", "requirement_conflicts", ["organisation_id"])
    op.create_index("ix_requirement_conflicts_issue_id", "requirement_conflicts", ["issue_id"])
    op.create_table("prd_versions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("organisation_id", sa.Integer(), sa.ForeignKey("organisations.id"), nullable=False),
        sa.Column("issue_id", sa.String(36), sa.ForeignKey("issues.id"), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("content", sa.JSON(), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("requirement_ids", sa.JSON(), nullable=False),
        sa.Column("created_by", sa.String(120), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("issue_id", "version_number"))
    op.create_index("ix_prd_versions_organisation_id", "prd_versions", ["organisation_id"])
    op.create_index("ix_prd_versions_issue_id", "prd_versions", ["issue_id"])
    op.create_table("prd_approvals",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("organisation_id", sa.Integer(), sa.ForeignKey("organisations.id"), nullable=False),
        sa.Column("issue_id", sa.String(36), sa.ForeignKey("issues.id"), nullable=False),
        sa.Column("prd_version_id", sa.String(36), sa.ForeignKey("prd_versions.id"), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("actor_id", sa.String(120), nullable=False),
        sa.Column("decision", sa.String(20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_prd_approvals_prd_version_id", "prd_approvals", ["prd_version_id"])
    op.create_table("engineering_tickets",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("organisation_id", sa.Integer(), sa.ForeignKey("organisations.id"), nullable=False),
        sa.Column("issue_id", sa.String(36), sa.ForeignKey("issues.id"), nullable=False),
        sa.Column("prd_version_id", sa.String(36), sa.ForeignKey("prd_versions.id"), nullable=False),
        sa.Column("title", sa.String(200), nullable=False), sa.Column("description", sa.Text(), nullable=False),
        sa.Column("acceptance_criteria", sa.JSON(), nullable=False),
        sa.Column("dependencies", sa.JSON(), nullable=False),
        sa.Column("requirement_ids", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_engineering_tickets_organisation_id", "engineering_tickets", ["organisation_id"])
    op.create_index("ix_engineering_tickets_issue_id", "engineering_tickets", ["issue_id"])
    op.create_index("ix_engineering_tickets_prd_version_id", "engineering_tickets", ["prd_version_id"])
    op.create_table("knowledge_records",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("organisation_id", sa.Integer(), sa.ForeignKey("organisations.id"), nullable=False),
        sa.Column("document_key", sa.String(200), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(40), nullable=False), sa.Column("title", sa.String(200), nullable=False),
        sa.Column("content", sa.Text(), nullable=False), sa.Column("source_ref", sa.String(500), nullable=False),
        sa.Column("authority", sa.String(40), nullable=False),
        sa.Column("verification_status", sa.String(30), nullable=False),
        sa.Column("valid_from", sa.DateTime(timezone=True)), sa.Column("valid_to", sa.DateTime(timezone=True)),
        sa.Column("created_by", sa.String(120), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("organisation_id", "document_key", "version_number"))
    op.create_index("ix_knowledge_records_organisation_id", "knowledge_records", ["organisation_id"])
    if op.get_bind().dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")
        op.execute("ALTER TABLE knowledge_records ADD COLUMN embedding vector(256)")
        op.execute("CREATE INDEX ix_knowledge_records_embedding ON knowledge_records USING hnsw (embedding vector_cosine_ops)")


def downgrade():
    for table, indexes in [
        ("knowledge_records", ["organisation_id"]),
        ("engineering_tickets", ["organisation_id", "issue_id", "prd_version_id"]),
        ("prd_approvals", ["prd_version_id"]),
        ("prd_versions", ["organisation_id", "issue_id"]),
        ("requirement_conflicts", ["organisation_id", "issue_id"]),
        ("stakeholder_requirements", ["organisation_id", "issue_id"]),
    ]:
        if table == "knowledge_records" and op.get_bind().dialect.name == "postgresql":
            op.drop_index("ix_knowledge_records_embedding", table_name=table)
        for column in indexes:
            op.drop_index(f"ix_{table}_{column}", table_name=table)
        op.drop_table(table)
