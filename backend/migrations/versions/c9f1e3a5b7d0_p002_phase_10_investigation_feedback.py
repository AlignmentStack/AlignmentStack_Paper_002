"""Paper 002 phase 10: the investigation feedback reassessment (researcher's decision 9)

Revision ID: c9f1e3a5b7d0
Revises: b7e9d1f3a5c8
Create Date: 2026-12-19

investigations + feedback_assessment_id: the feedback reassessment an investigation led to. The existing trigger
p2_investigations_guard makes it write-once like every other column (it compares every non-NULL column).
"""
import sqlalchemy as sa
from alembic import op

revision = "c9f1e3a5b7d0"
down_revision = "b7e9d1f3a5c8"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("investigations", sa.Column("feedback_assessment_id", sa.Integer(),
                                              sa.ForeignKey("agent_assessments.id"), nullable=True))


def downgrade() -> None:
    op.drop_column("investigations", "feedback_assessment_id")
