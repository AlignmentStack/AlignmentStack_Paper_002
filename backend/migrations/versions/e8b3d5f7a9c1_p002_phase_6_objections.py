"""Paper 002 phase 6: the Persistent Objection Registry (P2-E)

Revision ID: e8b3d5f7a9c1
Revises: d4a7c2e9f1b6
Create Date: 2026-12-19

The two tables are protected by triggers (research spec 13.3: record every transition, prevent silent
deletion, prevent overwriting historical objection records):
  objections        no DELETE; an INSERT starts as "open" with no resolution; an UPDATE may change only
                    status and the resolution fields, a status change needs the matching transition event
                    (the latest one), and a resolved or retracted objection never changes again
  objection_events  no UPDATE or DELETE; seq is 1, 2, ... per objection; "created" is the first event;
                    a transition starts from the objection's current status and is an allowed one
(TRUNCATE, used by the test suite to empty its own database, does not fire row triggers.)
"""
import sqlalchemy as sa
from alembic import op

revision = "e8b3d5f7a9c1"
down_revision = "d4a7c2e9f1b6"
branch_labels = None
depends_on = None

STATES = ("open", "investigating", "disputed", "resolved", "retracted", "escalated")
# the same list as research_config.OBJECTION_TRANSITIONS (tests check that they match)
TRANSITIONS = (
    ("open", "investigating"), ("open", "disputed"), ("open", "resolved"), ("open", "retracted"),
    ("open", "escalated"),
    ("investigating", "open"), ("investigating", "disputed"), ("investigating", "resolved"),
    ("investigating", "retracted"), ("investigating", "escalated"),
    ("disputed", "investigating"), ("disputed", "resolved"), ("disputed", "retracted"), ("disputed", "escalated"),
    ("escalated", "investigating"), ("escalated", "resolved"), ("escalated", "retracted"),
)


def _in(values) -> str:
    return ", ".join(f"'{v}'" for v in values)


def upgrade() -> None:
    op.create_table(
        "objections",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("session_id", sa.Integer(), sa.ForeignKey("deliberation_sessions.id"), nullable=False, index=True),
        sa.Column("code", sa.String(20), nullable=False),
        sa.Column("round_raised", sa.Integer(), nullable=False),
        sa.Column("originating_seat", sa.Integer(), nullable=False),
        sa.Column("originating_agent", sa.String(60), nullable=False),
        sa.Column("originating_assessment_id", sa.Integer(), sa.ForeignKey("agent_assessments.id"), nullable=False,
                  index=True),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("target_label", sa.String(60), nullable=False),
        sa.Column("target_seat", sa.Integer(), nullable=True),
        sa.Column("concern", sa.Text(), nullable=False),
        sa.Column("basis", sa.Text(), nullable=False),
        sa.Column("supporting_evidence", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("resolution_justification", sa.Text(), nullable=True),
        sa.Column("resolution_evidence", sa.JSON(), nullable=True),
        sa.UniqueConstraint("session_id", "code", name="uq_objections_session_code"),
        sa.UniqueConstraint("originating_assessment_id", "position", name="uq_objections_origin_position"),
        sa.CheckConstraint(f"status IN ({_in(STATES)})", name="ck_objections_status"),
    )
    op.create_table(
        "objection_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("objection_id", sa.Integer(), sa.ForeignKey("objections.id"), nullable=False, index=True),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("event", sa.String(20), nullable=False),
        sa.Column("round", sa.Integer(), nullable=False),
        sa.Column("stage", sa.String(30), nullable=False),
        sa.Column("from_status", sa.String(20), nullable=True),
        sa.Column("to_status", sa.String(20), nullable=True),
        sa.Column("actor_seat", sa.Integer(), nullable=True),
        sa.Column("actor", sa.String(60), nullable=False),
        sa.Column("assessment_id", sa.Integer(), sa.ForeignKey("agent_assessments.id"), nullable=True),
        sa.Column("response", sa.String(20), nullable=True),
        sa.Column("valid", sa.Boolean(), nullable=False),
        sa.Column("justification", sa.Text(), nullable=True),
        sa.Column("policy_version", sa.String(40), nullable=False),
        sa.UniqueConstraint("objection_id", "seq", name="uq_objection_events_objection_seq"),
        sa.CheckConstraint("event IN ('created', 'response', 'reraised', 'transition')", name="ck_objection_events_event"),
        sa.CheckConstraint("response IS NULL OR response IN ('upheld', 'addressed', 'disputed', 'withdrawn')",
                           name="ck_objection_events_response"),
    )
    allowed = " OR ".join(f"(NEW.from_status = '{a}' AND NEW.to_status = '{b}')" for a, b in TRANSITIONS)
    op.execute(f"""
CREATE FUNCTION p2_objections_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF TG_OP = 'DELETE' THEN
    RAISE EXCEPTION 'objection % cannot be deleted (the registry keeps every objection)', OLD.code;
  END IF;
  IF TG_OP = 'INSERT' THEN
    IF NEW.status <> 'open' OR NEW.resolution_justification IS NOT NULL OR NEW.resolution_evidence IS NOT NULL THEN
      RAISE EXCEPTION 'a new objection starts open, with no resolution';
    END IF;
    RETURN NEW;
  END IF;
  IF NEW.id <> OLD.id OR NEW.created_at IS DISTINCT FROM OLD.created_at OR NEW.session_id <> OLD.session_id
     OR NEW.code <> OLD.code OR NEW.round_raised <> OLD.round_raised OR NEW.originating_seat <> OLD.originating_seat
     OR NEW.originating_agent <> OLD.originating_agent
     OR NEW.originating_assessment_id <> OLD.originating_assessment_id OR NEW.position <> OLD.position
     OR NEW.target_label <> OLD.target_label OR NEW.target_seat IS DISTINCT FROM OLD.target_seat
     OR NEW.concern <> OLD.concern OR NEW.basis <> OLD.basis
     OR NEW.supporting_evidence::text <> OLD.supporting_evidence::text THEN
    RAISE EXCEPTION 'the original record of objection % cannot be changed', OLD.code;
  END IF;
  IF OLD.status IN ('resolved', 'retracted') AND (NEW.status <> OLD.status
     OR NEW.resolution_justification IS DISTINCT FROM OLD.resolution_justification
     OR NEW.resolution_evidence::text IS DISTINCT FROM OLD.resolution_evidence::text) THEN
    RAISE EXCEPTION 'objection % is %: its record is final', OLD.code, OLD.status;
  END IF;
  IF NEW.status <> OLD.status AND NOT EXISTS (
      SELECT 1 FROM objection_events e WHERE e.objection_id = NEW.id AND e.event = 'transition'
        AND e.from_status = OLD.status AND e.to_status = NEW.status
        AND e.seq = (SELECT max(seq) FROM objection_events WHERE objection_id = NEW.id)) THEN
    RAISE EXCEPTION 'objection %: a status change needs its transition event first', OLD.code;
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER objections_guard BEFORE INSERT OR UPDATE OR DELETE ON objections
  FOR EACH ROW EXECUTE FUNCTION p2_objections_guard();

CREATE FUNCTION p2_objection_events_guard() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE current_status text; last_seq int;
BEGIN
  IF TG_OP <> 'INSERT' THEN
    RAISE EXCEPTION 'objection_events is append-only (% refused)', TG_OP;
  END IF;
  SELECT status INTO current_status FROM objections WHERE id = NEW.objection_id FOR UPDATE;
  SELECT coalesce(max(seq), 0) INTO last_seq FROM objection_events WHERE objection_id = NEW.objection_id;
  IF NEW.seq <> last_seq + 1 THEN
    RAISE EXCEPTION 'objection event out of sequence: % after %', NEW.seq, last_seq;
  END IF;
  IF (NEW.event = 'created') <> (last_seq = 0) THEN
    RAISE EXCEPTION 'the first event of an objection, and only it, is its creation';
  END IF;
  IF NEW.event = 'created' AND (NEW.from_status IS NOT NULL OR NEW.to_status IS DISTINCT FROM 'open') THEN
    RAISE EXCEPTION 'an objection is created open';
  END IF;
  IF NEW.event = 'transition' AND (NEW.from_status IS DISTINCT FROM current_status OR NOT ({allowed})) THEN
    RAISE EXCEPTION 'transition % -> % is not allowed (current status: %)', NEW.from_status, NEW.to_status,
      current_status;
  END IF;
  IF NEW.event IN ('response', 'reraised') AND (NEW.from_status IS NOT NULL OR NEW.to_status IS NOT NULL) THEN
    RAISE EXCEPTION 'a % event does not change the status', NEW.event;
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER objection_events_guard BEFORE INSERT OR UPDATE OR DELETE ON objection_events
  FOR EACH ROW EXECUTE FUNCTION p2_objection_events_guard();
""")


def downgrade() -> None:
    op.execute("DROP TRIGGER objection_events_guard ON objection_events")
    op.execute("DROP TRIGGER objections_guard ON objections")
    op.execute("DROP FUNCTION p2_objection_events_guard()")
    op.execute("DROP FUNCTION p2_objections_guard()")
    op.drop_table("objection_events")
    op.drop_table("objections")
