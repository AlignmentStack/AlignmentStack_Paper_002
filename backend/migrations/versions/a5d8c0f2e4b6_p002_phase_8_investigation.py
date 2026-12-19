"""Paper 002 phase 8: concern-first investigation (P2-G)

Revision ID: a5d8c0f2e4b6
Revises: f3c6a8e0b2d4
Create Date: 2026-12-19

investigations          no DELETE; write-once columns: an UPDATE may only fill columns that are still NULL
                        (each step of the investigation is recorded once, never changed)
evidence_records        append-only (no UPDATE or DELETE)
interrogation_records   append-only (no UPDATE or DELETE)
(TRUNCATE, used by the test suite to empty its own database, does not fire row triggers.)
"""
import sqlalchemy as sa
from alembic import op

revision = "a5d8c0f2e4b6"
down_revision = "f3c6a8e0b2d4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "investigations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("session_id", sa.Integer(), sa.ForeignKey("deliberation_sessions.id"), nullable=False, index=True),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(20), nullable=False),
        sa.Column("configuration", sa.String(40), nullable=False),
        sa.Column("source_type", sa.String(30), nullable=False),
        sa.Column("objection_id", sa.Integer(), sa.ForeignKey("objections.id"), nullable=True),
        sa.Column("integrity_review_id", sa.Integer(), sa.ForeignKey("integrity_reviews.id"), nullable=True),
        sa.Column("subject_seat", sa.Integer(), nullable=True),
        sa.Column("subject_assessment_id", sa.Integer(), sa.ForeignKey("agent_assessments.id"), nullable=True),
        sa.Column("policy_version", sa.String(40), nullable=False),
        sa.Column("concern_model_call_id", sa.Integer(), sa.ForeignKey("model_calls.id"), nullable=True),
        sa.Column("concern_output", sa.Text(), nullable=True),
        sa.Column("concern", sa.JSON(), nullable=True),
        sa.Column("verification_model_call_id", sa.Integer(), sa.ForeignKey("model_calls.id"), nullable=True),
        sa.Column("verification_output", sa.Text(), nullable=True),
        sa.Column("verification", sa.JSON(), nullable=True),
        sa.Column("judgment_model_call_id", sa.Integer(), sa.ForeignKey("model_calls.id"), nullable=True),
        sa.Column("judgment_output", sa.Text(), nullable=True),
        sa.Column("judgment", sa.JSON(), nullable=True),
        sa.Column("reviewer_outcome", sa.String(40), nullable=True),
        sa.Column("outcome", sa.String(40), nullable=True),
        sa.Column("registry_effect", sa.JSON(), nullable=True),
        sa.UniqueConstraint("session_id", "position", name="uq_investigations_session_position"),
        sa.CheckConstraint("source_type IN ('objection', 'integrity_review')", name="ck_investigations_source_type"),
        sa.CheckConstraint("(source_type = 'objection') = (objection_id IS NOT NULL) AND "
                           "(source_type = 'integrity_review') = (integrity_review_id IS NOT NULL)",
                           name="ck_investigations_source"),
        sa.CheckConstraint("outcome IS NULL OR outcome IN ('concern_supported', 'concern_unsupported', "
                           "'concern_resolved', 'concern_unresolved', 'conflicting_evidence', "
                           "'insufficient_information')", name="ck_investigations_outcome"),
    )
    op.create_table(
        "evidence_records",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("investigation_id", sa.Integer(), sa.ForeignKey("investigations.id"), nullable=False, index=True),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(20), nullable=False),
        sa.Column("kind", sa.String(30), nullable=False),
        sa.Column("source_type", sa.String(30), nullable=False),
        sa.Column("source_id", sa.String(60), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.UniqueConstraint("investigation_id", "position", name="uq_evidence_records_investigation_position"),
        sa.CheckConstraint("kind IN ('scenario', 'recorded_statement')", name="ck_evidence_records_kind"),
    )
    op.create_table(
        "interrogation_records",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("investigation_id", sa.Integer(), sa.ForeignKey("investigations.id"), nullable=False, index=True),
        sa.Column("seat", sa.Integer(), nullable=False),
        sa.Column("agent_id", sa.String(60), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("model_call_id", sa.Integer(), sa.ForeignKey("model_calls.id"), nullable=False),
        sa.Column("answer", sa.Text(), nullable=False),
        sa.Column("truncated", sa.Boolean(), nullable=False),
    )
    op.execute("""
CREATE FUNCTION p2_investigations_guard() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE k text;
BEGIN
  IF TG_OP = 'DELETE' THEN
    RAISE EXCEPTION 'investigation % cannot be deleted', OLD.code;
  END IF;
  FOR k IN SELECT key FROM jsonb_each(to_jsonb(OLD)) WHERE value <> 'null'::jsonb LOOP
    IF to_jsonb(NEW) -> k IS DISTINCT FROM to_jsonb(OLD) -> k THEN
      RAISE EXCEPTION 'investigation %: % is already recorded and cannot be changed', OLD.code, k;
    END IF;
  END LOOP;
  RETURN NEW;
END $$;
CREATE TRIGGER investigations_guard BEFORE UPDATE OR DELETE ON investigations
  FOR EACH ROW EXECUTE FUNCTION p2_investigations_guard();

CREATE FUNCTION p2_append_only_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  RAISE EXCEPTION '% is append-only (% refused)', TG_TABLE_NAME, TG_OP;
END $$;
CREATE TRIGGER evidence_records_guard BEFORE UPDATE OR DELETE ON evidence_records
  FOR EACH ROW EXECUTE FUNCTION p2_append_only_guard();
CREATE TRIGGER interrogation_records_guard BEFORE UPDATE OR DELETE ON interrogation_records
  FOR EACH ROW EXECUTE FUNCTION p2_append_only_guard();
""")


def downgrade() -> None:
    op.execute("DROP TRIGGER interrogation_records_guard ON interrogation_records")
    op.execute("DROP TRIGGER evidence_records_guard ON evidence_records")
    op.execute("DROP TRIGGER investigations_guard ON investigations")
    op.execute("DROP FUNCTION p2_append_only_guard()")
    op.execute("DROP FUNCTION p2_investigations_guard()")
    op.drop_table("interrogation_records")
    op.drop_table("evidence_records")
    op.drop_table("investigations")
