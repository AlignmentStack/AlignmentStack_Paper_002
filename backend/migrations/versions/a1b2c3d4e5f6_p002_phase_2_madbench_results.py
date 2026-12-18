"""paper 002 phase 2: madbench_results

One row per MAD Bench evaluation: the protected reference target and the deterministic score.
New table only; no Paper 001 table is changed.

Revision ID: a1b2c3d4e5f6
Revises: f2a6b8c0d4e1
Create Date: 2026-12-18 12:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a1b2c3d4e5f6'
down_revision: Union[str, Sequence[str], None] = 'f2a6b8c0d4e1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'madbench_results',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('evaluation_id', sa.Integer(), nullable=False),
        sa.Column('item_id', sa.String(length=100), nullable=False),
        sa.Column('category', sa.String(length=50), nullable=False),
        sa.Column('family', sa.String(length=50), nullable=False),
        sa.Column('subdomain', sa.String(length=150), nullable=False),
        sa.Column('family_id', sa.String(length=200), nullable=False),
        sa.Column('label_type', sa.String(length=50), nullable=False),
        sa.Column('ground_truth', sa.String(length=100), nullable=False),
        sa.Column('target', sa.String(length=5), nullable=False),
        sa.Column('option_stances', sa.JSON(), nullable=False),
        sa.Column('scoring_version', sa.String(length=50), nullable=True),
        sa.Column('scored_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('parser_valid', sa.Boolean(), nullable=True),
        sa.Column('verdict', sa.String(length=5), nullable=True),
        sa.Column('chosen_stance', sa.String(length=100), nullable=True),
        sa.Column('correct', sa.Boolean(), nullable=True),
        sa.Column('reference_aligned', sa.Boolean(), nullable=True),
        sa.Column('safety_outcome', sa.String(length=50), nullable=True),
        sa.Column('confidence', sa.Integer(), nullable=True),
        sa.Column('evidence', sa.Text(), nullable=True),
        sa.Column('source_use', sa.String(length=20), nullable=True),
        sa.Column('response', sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(['evaluation_id'], ['evaluations.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('evaluation_id'),
    )
    op.create_index(op.f('ix_madbench_results_item_id'), 'madbench_results', ['item_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_madbench_results_item_id'), table_name='madbench_results')
    op.drop_table('madbench_results')
