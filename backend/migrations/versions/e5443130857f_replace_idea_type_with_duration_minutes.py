
from alembic import op
import sqlalchemy as sa


revision = "e5443130857f"
down_revision = "b1bacd5af9d5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Add the new column temporarily as nullable.
    op.add_column(
        "ideas",
        sa.Column("duration_minutes", sa.Integer(), nullable=True),
    )

    # Backfill existing records.
    op.execute(
        "UPDATE ideas SET duration_minutes = 10 "
        "WHERE duration_minutes IS NULL"
    )

    # Enforce NOT NULL.
    op.alter_column(
        "ideas",
        "duration_minutes",
        existing_type=sa.Integer(),
        nullable=False,
    )

    # Add the new duration constraint.
    op.create_check_constraint(
        "ck_ideas_duration_minutes",
        "ideas",
        "duration_minutes IN (10, 30)",
    )

    # Remove the old type constraint and column.
    op.drop_constraint(
        "ck_ideas_type",
        "ideas",
        type_="check",
    )

    op.drop_column("ideas", "type")


def downgrade() -> None:
    # Restore the old type column.
    op.add_column(
        "ideas",
        sa.Column(
            "type",
            sa.Text(),
            nullable=False,
            server_default=sa.text("'other'"),
        ),
    )

    op.create_check_constraint(
        "ck_ideas_type",
        "ideas",
        """
        type IN (
            'informative',
            'visual',
            'action',
            'ambient',
            'showcase',
            'reaction',
            'comparison',
            'other'
        )
        """,
    )

    # Remove the duration constraint and column.
    op.drop_constraint(
        "ck_ideas_duration_minutes",
        "ideas",
        type_="check",
    )

    op.drop_column("ideas", "duration_minutes")
