"""last public price of a listing (to announce price drops that needed approval)

Revision ID: e5d3b7a94c12
Revises: a1f7c2e93b58
Create Date: 2026-12-18 18:30:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'e5d3b7a94c12'
down_revision: Union[str, None] = 'a1f7c2e93b58'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('ticket_listings', schema=None) as batch_op:
        batch_op.add_column(sa.Column('last_live_price_cents', sa.Integer(), nullable=True))
    # tickets that were already announced: their current price is the public one
    op.execute("UPDATE ticket_listings SET last_live_price_cents = price_cents WHERE channel_posted_at IS NOT NULL")


def downgrade() -> None:
    with op.batch_alter_table('ticket_listings', schema=None) as batch_op:
        batch_op.drop_column('last_live_price_cents')
