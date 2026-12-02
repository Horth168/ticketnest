"""artist follows

Revision ID: d7b3f9a2c510
Revises: c4a8e2f17b90
Create Date: 2026-12-02 22:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'd7b3f9a2c510'
down_revision: Union[str, None] = 'c4a8e2f17b90'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'artist_follows',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('artist_id', sa.Integer(), nullable=False),
        sa.Column('last_notified_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.ForeignKeyConstraint(['artist_id'], ['artists.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', 'artist_id', name='uq_follow_user_artist'),
    )
    with op.batch_alter_table('artist_follows', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_artist_follows_user_id'), ['user_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_artist_follows_artist_id'), ['artist_id'], unique=False)
    with op.batch_alter_table('concerts', schema=None) as batch_op:
        batch_op.add_column(sa.Column('fans_notified_at', sa.DateTime(timezone=True), nullable=True))
    # concerts already on the site count as announced (followers are told only about new ones)
    op.execute("UPDATE concerts SET fans_notified_at = CURRENT_TIMESTAMP")


def downgrade() -> None:
    with op.batch_alter_table('concerts', schema=None) as batch_op:
        batch_op.drop_column('fans_notified_at')
    with op.batch_alter_table('artist_follows', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_artist_follows_artist_id'))
        batch_op.drop_index(batch_op.f('ix_artist_follows_user_id'))
    op.drop_table('artist_follows')
