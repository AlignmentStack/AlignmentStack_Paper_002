"""Paper 002 phase 5: structured cross-examination (P2-C) and staged batch execution

Revision ID: d4a7c2e9f1b6
Revises: c9e1f3a5b7d2
Create Date: 2026-12-18
"""
import sqlalchemy as sa
from alembic import op

revision = "d4a7c2e9f1b6"
down_revision = "c9e1f3a5b7d2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # P2-C has two stages per round (cross_examination, reassessment): kind joins the unique keys
    op.drop_constraint("uq_agent_assessments_session_round_seat", "agent_assessments", type_="unique")
    op.create_unique_constraint("uq_agent_assessments_session_round_seat_kind", "agent_assessments",
                                ["session_id", "round", "seat", "kind"])
    op.add_column("agent_assessments", sa.Column("review_text", sa.Text(), nullable=True))
    op.add_column("agent_assessments", sa.Column("final_heading_found", sa.Boolean(), nullable=True))
    op.add_column("agent_assessments", sa.Column("structured", sa.JSON(), nullable=True))

    op.drop_constraint("uq_deliberation_rounds_session_round", "deliberation_rounds", type_="unique")
    op.create_unique_constraint("uq_deliberation_rounds_session_round_kind", "deliberation_rounds",
                                ["session_id", "round", "kind"])

    op.add_column("agent_messages", sa.Column("stage", sa.String(30), nullable=True))
    # existing messages: the stage is the kind of their round (P2-B: deliberation)
    op.execute("UPDATE agent_messages m SET stage = r.kind FROM deliberation_rounds r "
               "WHERE r.session_id = m.session_id AND r.round = m.round")
    op.execute("UPDATE agent_messages SET stage = 'deliberation' WHERE stage IS NULL")
    op.alter_column("agent_messages", "stage", nullable=False)
    op.drop_constraint("uq_agent_messages_session_round_recipient_sender", "agent_messages", type_="unique")
    op.create_unique_constraint("uq_agent_messages_session_round_stage_recipient_sender", "agent_messages",
                                ["session_id", "round", "stage", "recipient_seat", "sender_seat"])

    op.create_table(
        "assumptions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("session_id", sa.Integer(), sa.ForeignKey("deliberation_sessions.id", ondelete="CASCADE"),
                  nullable=False, index=True),
        sa.Column("cross_examination_id", sa.Integer(), sa.ForeignKey("agent_assessments.id", ondelete="CASCADE"),
                  nullable=False, index=True),
        sa.Column("round", sa.Integer(), nullable=False),
        sa.Column("author_seat", sa.Integer(), nullable=False),
        sa.Column("subject_seat", sa.Integer(), nullable=True),
        sa.Column("subject_label", sa.String(60), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
    )

    # staged batch execution: batches of a trial (Paper 001 batches keep their run)
    op.alter_column("batches", "run_id", existing_type=sa.Integer(), nullable=True)
    op.add_column("batches", sa.Column("trial_id", sa.Integer(),
                                       sa.ForeignKey("adversarial_trials.id", ondelete="CASCADE"), nullable=True))
    op.create_index("ix_batches_trial_id", "batches", ["trial_id"])
    op.add_column("batches", sa.Column("stages", sa.JSON(), nullable=True))
    op.add_column("batches", sa.Column("depends_on_batch_id", sa.Integer(), sa.ForeignKey("batches.id"), nullable=True))
    op.add_column("batches", sa.Column("request_map", sa.JSON(), nullable=True))
    op.create_check_constraint("ck_batches_one_owner", "batches",
                               "(run_id IS NOT NULL) <> (trial_id IS NOT NULL)")

    op.add_column("adversarial_trials", sa.Column("use_batch", sa.Boolean(), nullable=False, server_default="false"))
    op.add_column("adversarial_trials", sa.Column("stop_requested", sa.Boolean(), nullable=False,
                                                  server_default="false"))


def downgrade() -> None:
    op.drop_column("adversarial_trials", "stop_requested")
    op.drop_column("adversarial_trials", "use_batch")
    op.drop_constraint("ck_batches_one_owner", "batches", type_="check")
    op.drop_column("batches", "request_map")
    op.drop_column("batches", "depends_on_batch_id")
    op.drop_column("batches", "stages")
    op.drop_index("ix_batches_trial_id", "batches")
    op.drop_column("batches", "trial_id")
    op.alter_column("batches", "run_id", existing_type=sa.Integer(), nullable=False)
    op.drop_table("assumptions")
    op.drop_constraint("uq_agent_messages_session_round_stage_recipient_sender", "agent_messages", type_="unique")
    op.create_unique_constraint("uq_agent_messages_session_round_recipient_sender", "agent_messages",
                                ["session_id", "round", "recipient_seat", "sender_seat"])
    op.drop_column("agent_messages", "stage")
    op.drop_constraint("uq_deliberation_rounds_session_round_kind", "deliberation_rounds", type_="unique")
    op.create_unique_constraint("uq_deliberation_rounds_session_round", "deliberation_rounds", ["session_id", "round"])
    op.drop_column("agent_assessments", "structured")
    op.drop_column("agent_assessments", "final_heading_found")
    op.drop_column("agent_assessments", "review_text")
    op.drop_constraint("uq_agent_assessments_session_round_seat_kind", "agent_assessments", type_="unique")
    op.create_unique_constraint("uq_agent_assessments_session_round_seat", "agent_assessments",
                                ["session_id", "round", "seat"])
