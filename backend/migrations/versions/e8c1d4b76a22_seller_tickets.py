"""full tickets uploaded by sellers after a sale

Revision ID: e8c1d4b76a22
Revises: d7b3f9a2c510
Create Date: 2026-12-04 12:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'e8c1d4b76a22'
down_revision: Union[str, None] = 'd7b3f9a2c510'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'seller_tickets',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('order_id', sa.Integer(), nullable=False),
        sa.Column('storage_key', sa.String(length=300), nullable=False),
        sa.Column('content_type', sa.String(length=60), nullable=False),
        sa.Column('original_name', sa.String(length=200), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.ForeignKeyConstraint(['order_id'], ['orders.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    with op.batch_alter_table('seller_tickets', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_seller_tickets_order_id'), ['order_id'], unique=False)
    # orders sold before this feature keep seller_asked_at empty, so no automatic reminders go out for them
    with op.batch_alter_table('orders', schema=None) as batch_op:
        batch_op.add_column(sa.Column('seller_asked_at', sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column('seller_reminders', sa.Integer(), server_default='0', nullable=False))


def downgrade() -> None:
    with op.batch_alter_table('orders', schema=None) as batch_op:
        batch_op.drop_column('seller_reminders')
        batch_op.drop_column('seller_asked_at')
    with op.batch_alter_table('seller_tickets', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_seller_tickets_order_id'))
    op.drop_table('seller_tickets')
