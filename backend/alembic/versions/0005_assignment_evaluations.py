"""add assignment evaluations table

Revision ID: 0005_assignment_evaluations
Revises: 0004_allow_user_deletion
Create Date: 2026-08-20
"""

from alembic import op
import sqlalchemy as sa


revision = "0005_assignment_evaluations"
down_revision = "0004_allow_user_deletion"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "assignment_evaluations",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "assignment_id",
            sa.String(length=36),
            sa.ForeignKey("document_assignments.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("criteria_group", sa.Integer(), nullable=False),
        sa.Column("quality_level", sa.String(length=50), nullable=False),
        sa.Column("quality_score", sa.Numeric(precision=3, scale=2), nullable=False),
        sa.Column("progress_level", sa.String(length=50), nullable=False),
        sa.Column("progress_score", sa.Numeric(precision=3, scale=2), nullable=False),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column(
            "evaluated_by",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "updated_by",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("evaluated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("assignee_id_snapshot", sa.String(length=36), nullable=False),
        sa.Column("assignee_name_snapshot", sa.String(length=255), nullable=False),
        sa.Column("department_id_snapshot", sa.String(length=36), nullable=True),
        sa.Column("department_name_snapshot", sa.String(length=255), nullable=True),
        sa.CheckConstraint("criteria_group >= 1 AND criteria_group <= 4", name="ck_assignment_evaluations_criteria_group"),
        sa.CheckConstraint("quality_score >= 0 AND quality_score <= 1", name="ck_assignment_evaluations_quality_score"),
        sa.CheckConstraint("progress_score >= 0 AND progress_score <= 1", name="ck_assignment_evaluations_progress_score"),
        sa.CheckConstraint(
            "quality_level IN ('excellent', 'good', 'completed', 'not_met_1', 'not_met_2', 'not_met_3', 'not_met_4_or_incomplete')",
            name="ck_assignment_evaluations_quality_level",
        ),
        sa.CheckConstraint(
            "progress_level IN ('excellent', 'good', 'late_1', 'late_2', 'late_3', 'late_4_or_incomplete')",
            name="ck_assignment_evaluations_progress_level",
        ),
    )

    op.create_index("ix_assignment_evaluations_assignment_id", "assignment_evaluations", ["assignment_id"], unique=True)
    op.create_index("ix_assignment_evaluations_criteria_group", "assignment_evaluations", ["criteria_group"])
    op.create_index("ix_assignment_evaluations_quality_level", "assignment_evaluations", ["quality_level"])
    op.create_index("ix_assignment_evaluations_progress_level", "assignment_evaluations", ["progress_level"])
    op.create_index("ix_assignment_evaluations_evaluated_by", "assignment_evaluations", ["evaluated_by"])
    op.create_index("ix_assignment_evaluations_updated_by", "assignment_evaluations", ["updated_by"])
    op.create_index("ix_assignment_evaluations_evaluated_at", "assignment_evaluations", ["evaluated_at"])
    op.create_index("ix_assignment_evaluations_assignee_id_snapshot", "assignment_evaluations", ["assignee_id_snapshot"])
    op.create_index("ix_assignment_evaluations_department_id_snapshot", "assignment_evaluations", ["department_id_snapshot"])


def downgrade() -> None:
    op.drop_index("ix_assignment_evaluations_department_id_snapshot", table_name="assignment_evaluations")
    op.drop_index("ix_assignment_evaluations_assignee_id_snapshot", table_name="assignment_evaluations")
    op.drop_index("ix_assignment_evaluations_evaluated_at", table_name="assignment_evaluations")
    op.drop_index("ix_assignment_evaluations_updated_by", table_name="assignment_evaluations")
    op.drop_index("ix_assignment_evaluations_evaluated_by", table_name="assignment_evaluations")
    op.drop_index("ix_assignment_evaluations_progress_level", table_name="assignment_evaluations")
    op.drop_index("ix_assignment_evaluations_quality_level", table_name="assignment_evaluations")
    op.drop_index("ix_assignment_evaluations_criteria_group", table_name="assignment_evaluations")
    op.drop_index("ix_assignment_evaluations_assignment_id", table_name="assignment_evaluations")
    op.drop_table("assignment_evaluations")
