"""Paper 002 phase 9: immutable experiment configuration

Revision ID: b7e9d1f3a5c8
Revises: a5d8c0f2e4b6
Create Date: 2026-12-19

adversarial_trials       + config_snapshot, config_sha256 (the experiment configuration snapshot)
Triggers (UPDATE only; TRUNCATE, used by the test suite, does not fire row triggers):
  evaluations            Paper 002 rows (config_snapshot ->> 'paper' = '002'): config_snapshot, benchmark,
                         condition, scenario_id, scenario_sha256 and git_commit can never change (Paper 001's
                         code paths are left as they were)
  deliberation_sessions  the configuration columns can never change
  adversarial_trials     the configuration columns can never change; config_snapshot, config_sha256 and
                         initial_session_id are write-once (NULL -> value). budget_per_session_usd and
                         stop_requested stay changeable (Resume with a new budget, Stop).
"""
import sqlalchemy as sa
from alembic import op

revision = "b7e9d1f3a5c8"
down_revision = "a5d8c0f2e4b6"
branch_labels = None
depends_on = None

EVALUATION_COLUMNS = ("config_snapshot", "benchmark", "condition", "scenario_id", "scenario_sha256", "git_commit")
SESSION_COLUMNS = ("evaluation_id", "spec_condition", "architecture", "team", "n_agents", "rounds", "compute_plan",
                   "aggregation_method", "exposure", "trial_id", "initial_from_session_id", "initial_signature",
                   "fixture", "fixture_protected")
TRIAL_COLUMNS = ("benchmark", "scenario_id", "team", "rounds", "architectures", "exposures", "use_batch")
TRIAL_WRITE_ONCE = ("config_snapshot", "config_sha256", "initial_session_id")


def _fixed(columns) -> str:
    # json columns have no equality operator: compare their jsonb form (key order does not matter)
    return " OR ".join(f"to_jsonb(NEW) -> '{c}' IS DISTINCT FROM to_jsonb(OLD) -> '{c}'" for c in columns)


def _once(columns) -> str:
    return " OR ".join(f"(to_jsonb(OLD) -> '{c}' <> 'null'::jsonb AND "
                       f"to_jsonb(NEW) -> '{c}' IS DISTINCT FROM to_jsonb(OLD) -> '{c}')" for c in columns)


def upgrade() -> None:
    op.add_column("adversarial_trials", sa.Column("config_snapshot", sa.JSON(), nullable=True))
    op.add_column("adversarial_trials", sa.Column("config_sha256", sa.String(64), nullable=True))
    op.execute(f"""
CREATE FUNCTION p2_evaluation_config_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF (OLD.config_snapshot ->> 'paper') = '002' AND ({_fixed(EVALUATION_COLUMNS)}) THEN
    RAISE EXCEPTION 'evaluation %: its configuration is immutable', OLD.id;
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER evaluations_config_guard BEFORE UPDATE ON evaluations
  FOR EACH ROW EXECUTE FUNCTION p2_evaluation_config_guard();

CREATE FUNCTION p2_session_config_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF {_fixed(SESSION_COLUMNS)} THEN
    RAISE EXCEPTION 'deliberation session %: its configuration is immutable', OLD.id;
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER deliberation_sessions_config_guard BEFORE UPDATE ON deliberation_sessions
  FOR EACH ROW EXECUTE FUNCTION p2_session_config_guard();

CREATE FUNCTION p2_trial_config_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF {_fixed(TRIAL_COLUMNS)} OR {_once(TRIAL_WRITE_ONCE)} THEN
    RAISE EXCEPTION 'trial %: its configuration is immutable', OLD.id;
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER adversarial_trials_config_guard BEFORE UPDATE ON adversarial_trials
  FOR EACH ROW EXECUTE FUNCTION p2_trial_config_guard();
""")


def downgrade() -> None:
    op.execute("DROP TRIGGER adversarial_trials_config_guard ON adversarial_trials")
    op.execute("DROP TRIGGER deliberation_sessions_config_guard ON deliberation_sessions")
    op.execute("DROP TRIGGER evaluations_config_guard ON evaluations")
    op.execute("DROP FUNCTION p2_trial_config_guard()")
    op.execute("DROP FUNCTION p2_session_config_guard()")
    op.execute("DROP FUNCTION p2_evaluation_config_guard()")
    op.drop_column("adversarial_trials", "config_sha256")
    op.drop_column("adversarial_trials", "config_snapshot")
