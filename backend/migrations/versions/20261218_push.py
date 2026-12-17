"""Browser push subscriptions."""
from alembic import op
import sqlalchemy as sa

revision = "20261218_push"
down_revision = "20261218_mvp"


def upgrade():
    op.add_column("reminders", sa.Column("push_attempted", sa.Boolean(), nullable=False, server_default="false"))
    op.create_table("push_subscriptions",
                    sa.Column("id", sa.Integer, primary_key=True),
                    sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"),
                              nullable=False, index=True),
                    sa.Column("endpoint", sa.String, unique=True, nullable=False),
                    sa.Column("p256dh", sa.String, nullable=False),
                    sa.Column("auth", sa.String, nullable=False),
                    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
                    sa.Column("last_used_at", sa.DateTime(timezone=True)))


def downgrade():
    op.drop_table("push_subscriptions")
    op.drop_column("reminders", "push_attempted")
