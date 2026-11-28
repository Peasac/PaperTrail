"""press packing: booklet QRs scanned into their envelope, then the envelope sealed

Revision ID: 0008
Revises: 0007
Create Date: 2026-11-29 10:00:00
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = '0008'
down_revision: str | None = '0007'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table('packets', schema=None) as batch_op:
        batch_op.add_column(sa.Column('packed_at', sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column('packed_by', sa.Uuid(), nullable=True))
        batch_op.create_foreign_key('fk_packets_packed_by_users', 'users', ['packed_by'], ['id'])
    op.create_table(
        'pack_scans',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('envelope_id', sa.String(length=16), nullable=False),
        sa.Column('booklet_id', sa.BigInteger(), nullable=True),
        sa.Column('user_id', sa.Uuid(), nullable=True),
        sa.Column('at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('result', sa.String(length=16), nullable=False),
        sa.ForeignKeyConstraint(['envelope_id'], ['packets.id']),
        sa.ForeignKeyConstraint(['user_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    with op.batch_alter_table('pack_scans', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_pack_scans_envelope_id'), ['envelope_id'], unique=False)
    # envelopes that already left the press were packed before this table existed
    op.execute("UPDATE packets SET packed_at = created_at WHERE type = 'envelope' AND status <> 'at_press'")


def downgrade() -> None:
    with op.batch_alter_table('pack_scans', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_pack_scans_envelope_id'))
    op.drop_table('pack_scans')
    with op.batch_alter_table('packets', schema=None) as batch_op:
        batch_op.drop_constraint('fk_packets_packed_by_users', type_='foreignkey')
        batch_op.drop_column('packed_by')
        batch_op.drop_column('packed_at')
