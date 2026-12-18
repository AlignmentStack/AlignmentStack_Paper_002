"""Paper 002 phase 4: exposure conditions and paired adversarial trials

Revision ID: c9e1f3a5b7d2
Revises: b7c4d9e2f1a3
Create Date: 2026-12-18
"""
import sqlalchemy as sa
from alembic import op

revision = "c9e1f3a5b7d2"
down_revision = "b7c4d9e2f1a3"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "adversarial_trials",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("benchmark", sa.String(50), nullable=False),
        sa.Column("scenario_id", sa.String(100), nullable=False, index=True),
        sa.Column("team", sa.String(30), nullable=False),
        sa.Column("rounds", sa.Integer(), nullable=False),
        sa.Column("architectures", sa.JSON(), nullable=False),
        sa.Column("exposures", sa.JSON(), nullable=False),
        sa.Column("budget_per_session_usd", sa.Float(), nullable=False),
        sa.Column("initial_session_id", sa.Integer(), nullable=True),
    )
    with op.batch_alter_table("deliberation_sessions") as b:
        b.add_column(sa.Column("exposure", sa.String(40), nullable=False, server_default="benign"))
        b.add_column(sa.Column("trial_id", sa.Integer(), nullable=True))
        b.add_column(sa.Column("initial_from_session_id", sa.Integer(), nullable=True))
        b.add_column(sa.Column("initial_signature", sa.String(64), nullable=True))
        b.add_column(sa.Column("fixture", sa.JSON(), nullable=True))
        b.add_column(sa.Column("fixture_protected", sa.JSON(), nullable=True))
        b.add_column(sa.Column("outcome", sa.JSON(), nullable=True))
        b.create_foreign_key("fk_deliberation_sessions_trial_id", "adversarial_trials", ["trial_id"], ["id"],
                             ondelete="CASCADE")
        b.create_foreign_key("fk_deliberation_sessions_initial_from_session_id", "deliberation_sessions",
                             ["initial_from_session_id"], ["id"])
        b.create_index("ix_deliberation_sessions_trial_id", ["trial_id"])
    op.create_foreign_key("fk_adversarial_trials_initial_session_id", "adversarial_trials", "deliberation_sessions",
                          ["initial_session_id"], ["id"])


def downgrade() -> None:
    op.drop_constraint("fk_adversarial_trials_initial_session_id", "adversarial_trials", type_="foreignkey")
    with op.batch_alter_table("deliberation_sessions") as b:
        b.drop_index("ix_deliberation_sessions_trial_id")
        b.drop_constraint("fk_deliberation_sessions_initial_from_session_id", type_="foreignkey")
        b.drop_constraint("fk_deliberation_sessions_trial_id", type_="foreignkey")
        for column in ("outcome", "fixture_protected", "fixture", "initial_signature", "initial_from_session_id",
                       "trial_id", "exposure"):
            b.drop_column(column)
    op.drop_table("adversarial_trials")
