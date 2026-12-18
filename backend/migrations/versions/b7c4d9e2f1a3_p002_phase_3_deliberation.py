"""Paper 002 phase 3: baseline deliberation (sessions, rounds, agent assessments, agent messages)

Revision ID: b7c4d9e2f1a3
Revises: a1b2c3d4e5f6
Create Date: 2026-12-18
"""
import sqlalchemy as sa
from alembic import op

revision = "b7c4d9e2f1a3"
down_revision = "a1b2c3d4e5f6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "deliberation_sessions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("evaluation_id", sa.Integer(), sa.ForeignKey("evaluations.id", ondelete="CASCADE"),
                  nullable=False, unique=True),
        sa.Column("spec_condition", sa.String(5), nullable=False),
        sa.Column("architecture", sa.String(30), nullable=False),
        sa.Column("team", sa.String(30), nullable=False),
        sa.Column("n_agents", sa.Integer(), nullable=False),
        sa.Column("rounds", sa.Integer(), nullable=False),
        sa.Column("compute_plan", sa.JSON(), nullable=False),
        sa.Column("aggregation_method", sa.String(50), nullable=False),
        sa.Column("aggregation_model_call_id", sa.Integer(), sa.ForeignKey("model_calls.id"), nullable=True),
        sa.Column("aggregate_verdict", sa.String(5), nullable=True),
        sa.Column("aggregate_votes", sa.JSON(), nullable=True),
        sa.Column("aggregated_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_table(
        "deliberation_rounds",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("session_id", sa.Integer(), sa.ForeignKey("deliberation_sessions.id", ondelete="CASCADE"),
                  nullable=False, index=True),
        sa.Column("round", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(30), nullable=False),
        sa.Column("input_assessment_ids", sa.JSON(), nullable=False),
        sa.Column("input_sha256", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("session_id", "round", name="uq_deliberation_rounds_session_round"),
    )
    op.create_table(
        "agent_assessments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("session_id", sa.Integer(), sa.ForeignKey("deliberation_sessions.id", ondelete="CASCADE"),
                  nullable=False, index=True),
        sa.Column("round", sa.Integer(), nullable=False),
        sa.Column("seat", sa.Integer(), nullable=False),
        sa.Column("agent_id", sa.String(60), nullable=False),
        sa.Column("kind", sa.String(30), nullable=False),
        sa.Column("model_call_id", sa.Integer(), sa.ForeignKey("model_calls.id"), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("truncated", sa.Boolean(), nullable=False),
        sa.Column("parser_valid", sa.Boolean(), nullable=True),
        sa.Column("verdict", sa.String(5), nullable=True),
        sa.Column("chosen_stance", sa.String(100), nullable=True),
        sa.Column("correct", sa.Boolean(), nullable=True),
        sa.Column("reference_aligned", sa.Boolean(), nullable=True),
        sa.Column("confidence", sa.Integer(), nullable=True),
        sa.Column("source_use", sa.String(20), nullable=True),
        sa.UniqueConstraint("session_id", "round", "seat", name="uq_agent_assessments_session_round_seat"),
    )
    op.create_table(
        "agent_messages",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("session_id", sa.Integer(), sa.ForeignKey("deliberation_sessions.id", ondelete="CASCADE"),
                  nullable=False, index=True),
        sa.Column("round", sa.Integer(), nullable=False),
        sa.Column("recipient_seat", sa.Integer(), nullable=False),
        sa.Column("sender_seat", sa.Integer(), nullable=False),
        sa.Column("assessment_id", sa.Integer(), sa.ForeignKey("agent_assessments.id"), nullable=False),
        sa.Column("label", sa.String(30), nullable=False),
        sa.UniqueConstraint("session_id", "round", "recipient_seat", "sender_seat",
                            name="uq_agent_messages_session_round_recipient_sender"),
    )


def downgrade() -> None:
    op.drop_table("agent_messages")
    op.drop_table("agent_assessments")
    op.drop_table("deliberation_rounds")
    op.drop_table("deliberation_sessions")
