"""add research processing fields

Revision ID: 90d64145d39b
Revises: a527ea05b7c3
Create Date: 2026-11-20 09:58:40.197580

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '90d64145d39b'
down_revision: Union[str, Sequence[str], None] = 'a527ea05b7c3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None



def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "researches",
        sa.Column(
            "attempts",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
    )
    op.add_column(
        "researches",
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )
    op.add_column(
        "researches",
        sa.Column(
            "completed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )
    op.add_column(
        "researches",
        sa.Column(
            "error_message",
            sa.Text(),
            nullable=True,
        ),
    )

    op.create_check_constraint(
        "ck_researches_attempts",
        "researches",
        "attempts >= 0",
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint(
        "ck_researches_attempts",
        "researches",
        type_="check",
    )

    op.drop_column("researches", "error_message")
    op.drop_column("researches", "completed_at")
    op.drop_column("researches", "started_at")
    op.drop_column("researches", "attempts")

