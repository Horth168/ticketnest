"""ask sellers whether they still have the ticket

Revision ID: a1f7c2e93b58
Revises: f3a9d5c81e47
Create Date: 2026-12-04 14:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'a1f7c2e93b58'
down_revision: Union[str, None] = 'f3a9d5c81e47'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('ticket_listings', schema=None) as batch_op:
        batch_op.add_column(sa.Column('still_asked_at', sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column('still_confirmed_at', sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.execute("UPDATE ticket_listings SET status = 'disabled' WHERE status = 'paused'")
    with op.batch_alter_table('ticket_listings', schema=None) as batch_op:
        batch_op.drop_column('still_confirmed_at')
        batch_op.drop_column('still_asked_at')
