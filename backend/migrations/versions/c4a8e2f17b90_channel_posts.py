"""telegram channel posts

Revision ID: c4a8e2f17b90
Revises: de69ed016995
Create Date: 2026-12-02 10:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'c4a8e2f17b90'
down_revision: Union[str, None] = 'de69ed016995'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('concerts', schema=None) as batch_op:
        batch_op.add_column(sa.Column('channel_posted_at', sa.DateTime(timezone=True), nullable=True))
    with op.batch_alter_table('ticket_listings', schema=None) as batch_op:
        batch_op.add_column(sa.Column('channel_posted_at', sa.DateTime(timezone=True), nullable=True))
    # concerts and tickets already on sale before the channel existed count as posted (no flood on launch)
    op.execute("UPDATE concerts SET channel_posted_at = CURRENT_TIMESTAMP")
    op.execute("UPDATE ticket_listings SET channel_posted_at = CURRENT_TIMESTAMP")


def downgrade() -> None:
    with op.batch_alter_table('ticket_listings', schema=None) as batch_op:
        batch_op.drop_column('channel_posted_at')
    with op.batch_alter_table('concerts', schema=None) as batch_op:
        batch_op.drop_column('channel_posted_at')
