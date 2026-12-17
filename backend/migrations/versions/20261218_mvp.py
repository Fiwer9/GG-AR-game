"""MVP: profiles, activation, attendance, reminders and content."""
from alembic import op
import sqlalchemy as sa

revision = "20261218_mvp"
down_revision = "bbee6fea71e2"


def upgrade():
    for name in ("avatar", "reminders"):
        op.add_column("users", sa.Column(name, sa.JSON()))
    for name in ("temporary_until", "reset_until"):
        op.add_column("users", sa.Column(name, sa.DateTime(timezone=True)))
    op.add_column("users", sa.Column("reset_hash", sa.String(64), unique=True))
    op.add_column("users", sa.Column("temporary_used", sa.Boolean(), nullable=False, server_default="false"))
    op.add_column("users", sa.Column("token_version", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("tasks", sa.Column("presentation", sa.JSON()))
    op.add_column("tasks", sa.Column("lifecycle", sa.String(16), nullable=False, server_default="published"))
    op.execute("UPDATE tasks SET lifecycle='disabled' WHERE NOT is_active")
    op.drop_constraint("ck_office_visits_status", "office_visits")
    op.create_check_constraint("ck_office_visits_status", "office_visits",
                               "status IN ('open','closed','corrected','missing_exit')")
    op.execute("""
        CREATE TABLE qr_devices (
          id serial PRIMARY KEY, office_id int NOT NULL REFERENCES offices(id),
          key_hash varchar UNIQUE NOT NULL, active boolean NOT NULL, last_seen timestamptz
        );
        CREATE TABLE attendance_weeks (
          id serial PRIMARY KEY, user_id int NOT NULL REFERENCES users(id) ON DELETE CASCADE,
          week_start date NOT NULL, status varchar NOT NULL, streak int NOT NULL,
          assessed int NOT NULL, charged int NOT NULL, refunded_at timestamptz,
          UNIQUE(user_id,week_start)
        );
        CREATE TABLE reminders (
          id serial PRIMARY KEY, user_id int NOT NULL REFERENCES users(id) ON DELETE CASCADE,
          day date NOT NULL, kind varchar NOT NULL, created_at timestamptz NOT NULL,
          read boolean NOT NULL, UNIQUE(user_id,day,kind)
        )
    """)


def downgrade():
    for table in ("reminders", "attendance_weeks", "qr_devices"):
        op.drop_table(table)
    op.execute("UPDATE office_visits SET status='closed' WHERE status='missing_exit'")
    op.drop_constraint("ck_office_visits_status", "office_visits")
    op.create_check_constraint("ck_office_visits_status", "office_visits",
                               "status IN ('open','closed','corrected')")
    for name in ("lifecycle", "presentation"):
        op.drop_column("tasks", name)
    for name in ("avatar", "reminders", "temporary_until", "reset_until", "reset_hash", "temporary_used", "token_version"):
        op.drop_column("users", name)
