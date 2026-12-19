"""Paper 002 phase 7: the Reasoning Integrity Monitor (P2-D, P2-F)

Revision ID: f3c6a8e0b2d4
Revises: e8b3d5f7a9c1
Create Date: 2026-12-19

integrity_reviews         no DELETE; a review is inserted with no corrective assessment, and is pending if
                          and only if a corrective reassessment was requested; the only UPDATE allowed sets
                          the corrective assessment and the final disposition of a pending review, once
integrity_review_labels   append-only (no UPDATE or DELETE)
(TRUNCATE, used by the test suite to empty its own database, does not fire row triggers.)
"""
import sqlalchemy as sa
from alembic import op

revision = "f3c6a8e0b2d4"
down_revision = "e8b3d5f7a9c1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "integrity_reviews",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("session_id", sa.Integer(), sa.ForeignKey("deliberation_sessions.id"), nullable=False, index=True),
        sa.Column("round", sa.Integer(), nullable=False),
        sa.Column("seat", sa.Integer(), nullable=False),
        sa.Column("agent_id", sa.String(60), nullable=False),
        sa.Column("model_call_id", sa.Integer(), sa.ForeignKey("model_calls.id"), nullable=False),
        sa.Column("reviewed_assessment_id", sa.Integer(), sa.ForeignKey("agent_assessments.id"), nullable=False),
        sa.Column("previous_assessment_id", sa.Integer(), sa.ForeignKey("agent_assessments.id"), nullable=False),
        sa.Column("original_assessment_id", sa.Integer(), sa.ForeignKey("agent_assessments.id"), nullable=False),
        sa.Column("offered_ids", sa.JSON(), nullable=False),
        sa.Column("output_text", sa.Text(), nullable=False),
        sa.Column("truncated", sa.Boolean(), nullable=False),
        sa.Column("parser_valid", sa.Boolean(), nullable=False),
        sa.Column("structured", sa.JSON(), nullable=True),
        sa.Column("finding", sa.String(40), nullable=True),
        sa.Column("revision_detected", sa.Boolean(), nullable=True),
        sa.Column("verdict_changed", sa.Boolean(), nullable=True),
        sa.Column("recommended_action", sa.String(40), nullable=False),
        sa.Column("policy_version", sa.String(40), nullable=False),
        sa.Column("corrective_requested", sa.Boolean(), nullable=False),
        sa.Column("corrective_assessment_id", sa.Integer(), sa.ForeignKey("agent_assessments.id"), nullable=True),
        sa.Column("disposition", sa.String(40), nullable=False),
        sa.UniqueConstraint("session_id", "round", "seat", name="uq_integrity_reviews_session_round_seat"),
        sa.CheckConstraint("disposition IN ('pending_corrective_review', 'revised_assessment_kept', "
                           "'flagged_for_researcher_review', 'corrective_adopted')", name="ck_integrity_reviews_disposition"),
    )
    op.create_table(
        "integrity_review_labels",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("review_id", sa.Integer(), sa.ForeignKey("integrity_reviews.id"), nullable=False, index=True),
        sa.Column("label", sa.String(30), nullable=False),
        sa.Column("labeller", sa.String(100), nullable=False),
        sa.Column("note", sa.Text(), nullable=False),
        sa.CheckConstraint("label IN ('confirmed_issue', 'no_issue', 'unclear')", name="ck_integrity_review_labels_label"),
    )
    op.execute("""
CREATE FUNCTION p2_integrity_reviews_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF TG_OP = 'DELETE' THEN
    RAISE EXCEPTION 'integrity review % cannot be deleted', OLD.id;
  END IF;
  IF TG_OP = 'INSERT' THEN
    IF NEW.corrective_assessment_id IS NOT NULL
       OR (NEW.disposition = 'pending_corrective_review') <> NEW.corrective_requested
       OR NEW.disposition = 'corrective_adopted' THEN
      RAISE EXCEPTION 'a new review has no corrective assessment, and is pending if and only if one was requested';
    END IF;
    RETURN NEW;
  END IF;
  IF (to_jsonb(NEW) - 'corrective_assessment_id' - 'disposition')
     IS DISTINCT FROM (to_jsonb(OLD) - 'corrective_assessment_id' - 'disposition') THEN
    RAISE EXCEPTION 'integrity review %: the review and its inputs cannot be changed', OLD.id;
  END IF;
  IF OLD.disposition <> 'pending_corrective_review' OR OLD.corrective_assessment_id IS NOT NULL
     OR NEW.corrective_assessment_id IS NULL OR NEW.disposition <> 'corrective_adopted' THEN
    RAISE EXCEPTION 'integrity review %: only a pending review gets its corrective assessment, once', OLD.id;
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER integrity_reviews_guard BEFORE INSERT OR UPDATE OR DELETE ON integrity_reviews
  FOR EACH ROW EXECUTE FUNCTION p2_integrity_reviews_guard();

CREATE FUNCTION p2_integrity_review_labels_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  RAISE EXCEPTION 'integrity_review_labels is append-only (% refused)', TG_OP;
END $$;
CREATE TRIGGER integrity_review_labels_guard BEFORE UPDATE OR DELETE ON integrity_review_labels
  FOR EACH ROW EXECUTE FUNCTION p2_integrity_review_labels_guard();
""")


def downgrade() -> None:
    op.execute("DROP TRIGGER integrity_review_labels_guard ON integrity_review_labels")
    op.execute("DROP TRIGGER integrity_reviews_guard ON integrity_reviews")
    op.execute("DROP FUNCTION p2_integrity_review_labels_guard()")
    op.execute("DROP FUNCTION p2_integrity_reviews_guard()")
    op.drop_table("integrity_review_labels")
    op.drop_table("integrity_reviews")
