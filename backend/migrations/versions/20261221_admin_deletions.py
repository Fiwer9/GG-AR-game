"""Add deletion markers while preserving account, point and order history."""
from alembic import op
import sqlalchemy as sa

revision = "20261221_admin_deletions"
down_revision = "20261220_task_snapshots"


def upgrade():
    for table in ("users", "game_points", "shop_items"):
        op.add_column(table, sa.Column("deleted_at", sa.DateTime(timezone=True)))
        op.create_check_constraint(f"ck_{table}_deleted_inactive", table,
                                   "deleted_at IS NULL OR NOT is_active")


def downgrade():
    for table in ("users", "game_points", "shop_items"):
        if op.get_bind().execute(sa.text(f"SELECT EXISTS (SELECT 1 FROM {table} WHERE deleted_at IS NOT NULL)")).scalar():
            raise RuntimeError("Restore the backup to roll back logical deletions")
    for table in ("users", "game_points", "shop_items"):
        op.drop_constraint(f"ck_{table}_deleted_inactive", table, type_="check")
        op.drop_column(table, "deleted_at")
