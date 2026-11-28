"""driver trips: location pings between two scans

Revision ID: 0009
Revises: 0008
Create Date: 2026-11-29 11:00:00
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = '0009'
down_revision: str | None = '0008'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        'trips',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('packet_id', sa.String(length=16), nullable=False),
        sa.Column('driver_id', sa.Uuid(), nullable=False),
        sa.Column('from_checkpoint_id', sa.Uuid(), nullable=False),
        sa.Column('to_checkpoint_id', sa.Uuid(), nullable=False),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('ended_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('status', sa.String(length=16), nullable=False),
        sa.ForeignKeyConstraint(['packet_id'], ['packets.id']),
        sa.ForeignKeyConstraint(['driver_id'], ['users.id']),
        sa.ForeignKeyConstraint(['from_checkpoint_id'], ['route_checkpoints.id']),
        sa.ForeignKeyConstraint(['to_checkpoint_id'], ['route_checkpoints.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    with op.batch_alter_table('trips', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_trips_packet_id'), ['packet_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_trips_driver_id'), ['driver_id'], unique=False)
    op.create_table(
        'trip_pings',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('trip_id', sa.Uuid(), nullable=False),
        sa.Column('at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('lat', sa.Float(), nullable=False),
        sa.Column('lng', sa.Float(), nullable=False),
        sa.Column('accuracy_m', sa.Float(), nullable=False),
        sa.Column('server_time', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['trip_id'], ['trips.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    with op.batch_alter_table('trip_pings', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_trip_pings_trip_id'), ['trip_id'], unique=False)


def downgrade() -> None:
    with op.batch_alter_table('trip_pings', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_trip_pings_trip_id'))
    op.drop_table('trip_pings')
    with op.batch_alter_table('trips', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_trips_driver_id'))
        batch_op.drop_index(batch_op.f('ix_trips_packet_id'))
    op.drop_table('trips')
