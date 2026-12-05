"""remove_duration_minutes_from_ideas

Revision ID: 8fb2c1d1243e
Revises: f40c3c26b5d2
Create Date: 2026-12-05 11:43:17.562791

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '8fb2c1d1243e'
down_revision: Union[str, Sequence[str], None] = 'f40c3c26b5d2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_constraint(
        "ck_ideas_duration_minutes",
        "ideas",
        type_="check",
    )
    op.drop_column("ideas", "duration_minutes")


def downgrade() -> None:
    op.add_column(
        "ideas",
        sa.Column(
            "duration_minutes",
            sa.Integer(),
            nullable=False,
            server_default="10",
        ),
    )
    op.create_check_constraint(
        "ck_ideas_duration_minutes",
        "ideas",
        "duration_minutes IN (10, 30)",
    )
    op.alter_column("ideas", "duration_minutes", server_default=None)