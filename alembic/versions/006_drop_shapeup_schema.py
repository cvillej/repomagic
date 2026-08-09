"""Drop shapeup schema (planning moved to circleai).

Revision ID: 006
Revises: 005
Create Date: 2026-08-09
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "006"
down_revision: Union[str, None] = "005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(sa.text("DROP SCHEMA IF EXISTS shapeup CASCADE"))


def downgrade() -> None:
    raise NotImplementedError("shapeup schema was removed; restore from circleai if needed")
