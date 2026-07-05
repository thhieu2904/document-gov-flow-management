"""allow user deletion and update constraints

Revision ID: 0004_allow_user_deletion
Revises: 0003_roles_review_workflow
Create Date: 2026-07-05
"""

from alembic import op
import sqlalchemy as sa

revision = "0004_allow_user_deletion"
down_revision = "0003_roles_review_workflow"
branch_labels = None
depends_on = None


# Info format: (table_name, column_name, nullable_changed)
# nullable_changed is True if the column was originally NOT NULL and needs to become nullable.
COLUMNS_INFO = [
    ("documents", "created_by", True),
    ("document_assignments", "assigned_by", True),
    ("document_assignments", "assignee_id", True),
    ("assignment_reviews", "reviewer_id", True),
    ("document_comments", "user_id", True),
    ("document_attachments", "uploaded_by", True),
    ("email_logs", "recipient_user_id", False),
    ("kpi_periods", "created_by", True),
    ("kpi_results", "updated_by", False),
]


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    for table_name, column_name, nullable_changed in COLUMNS_INFO:
        # Find constraint name using inspector
        fkeys = inspector.get_foreign_keys(table_name)
        fk_name = None
        for fk in fkeys:
            if column_name in fk["constrained_columns"]:
                fk_name = fk["name"]
                break

        if not fk_name:
            raise ValueError(
                f"Foreign key constraint for table '{table_name}', column '{column_name}' not found."
            )

        # Drop existing constraint
        op.drop_constraint(fk_name, table_name, type_="foreignkey")

        # Make column nullable if required
        if nullable_changed:
            op.alter_column(table_name, column_name, nullable=True)

        # Re-create constraint with ON DELETE SET NULL
        op.create_foreign_key(
            fk_name,
            table_name,
            "users",
            [column_name],
            ["id"],
            ondelete="SET NULL",
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    for table_name, column_name, nullable_changed in COLUMNS_INFO:
        # Find constraint name
        fkeys = inspector.get_foreign_keys(table_name)
        fk_name = None
        for fk in fkeys:
            if column_name in fk["constrained_columns"]:
                fk_name = fk["name"]
                break

        if not fk_name:
            raise ValueError(
                f"Foreign key constraint for table '{table_name}', column '{column_name}' not found during downgrade."
            )

        # Drop the SET NULL constraint
        op.drop_constraint(fk_name, table_name, type_="foreignkey")

        # Revert nullable if required (note: will fail if active NULL values exist in the database)
        if nullable_changed:
            op.alter_column(table_name, column_name, nullable=False)

        # Re-create original constraint
        op.create_foreign_key(
            fk_name,
            table_name,
            "users",
            [column_name],
            ["id"],
        )
