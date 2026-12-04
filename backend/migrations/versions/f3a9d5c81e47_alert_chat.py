"""where the bot sends a customer's alerts (separate from Telegram sign-in)

Revision ID: f3a9d5c81e47
Revises: e8c1d4b76a22
Create Date: 2026-12-04 13:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'f3a9d5c81e47'
down_revision: Union[str, None] = 'e8c1d4b76a22'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.add_column(sa.Column('alert_chat_id', sa.BigInteger(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.drop_column('alert_chat_id')
