"""Freeze existing assignments and add logical deletion for games."""
from alembic import op
import sqlalchemy as sa

revision = "20261220_task_snapshots"
down_revision = "20261219_frontend"


def upgrade():
    op.add_column("tasks", sa.Column("deleted_at", sa.DateTime(timezone=True)))
    op.add_column("tasks", sa.Column("deleted_by", sa.Integer(),
                                    sa.ForeignKey("users.id", ondelete="SET NULL")))
    op.execute("""
        UPDATE task_completions AS c
        SET answers = COALESCE(c.answers, '{}'::jsonb) || jsonb_build_object(
            'snapshot', jsonb_build_object(
                'task', jsonb_build_object('id', t.id, 'title', t.title, 'description', t.description,
                    'task_type', t.task_type, 'presentation', t.presentation, 'reward_coins', t.reward_coins),
                'rewards', jsonb_build_object('question', 10, 'blitz_per_correct', 5, 'blitz_all_correct_bonus', 5,
                    'route_step', 10, 'route_completion_bonus', 15, 'daily_first_action', 5)
                    || COALESCE((SELECT e.metadata->'settings'->'rewards'
                                 FROM activity_events e WHERE e.event_type = 'admin.settings_updated'
                                 AND e.occurred_at <= a.assigned_at
                                 ORDER BY e.occurred_at DESC, e.id DESC LIMIT 1), '{}'::jsonb),
                'questions', COALESCE((
                    SELECT jsonb_agg(jsonb_build_object('id', q.id, 'text', q.text,
                        'question_type', q.question_type, 'options', COALESCE((
                            SELECT jsonb_agg(jsonb_build_object('id', o.id, 'text', o.text,
                                                              'is_correct', o.is_correct))
                            FROM question_options o WHERE o.question_id = q.id
                        ), '[]'::jsonb)))
                    FROM questions q WHERE q.task_id = t.id
                ), '[]'::jsonb)
            ))
        FROM task_assignments a JOIN tasks t ON t.id = a.task_id
        WHERE c.assignment_id = a.id AND NOT COALESCE(c.answers ? 'snapshot', false)
    """)


def downgrade():
    raise RuntimeError("Restore the pre-upgrade backup: older code cannot read frozen questions or deleted games safely")
