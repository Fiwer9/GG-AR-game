"""Persistent profile, office merchandise and purchase receipts."""
from alembic import op
import sqlalchemy as sa

revision = "20261219_frontend"
down_revision = "20261218_push"


def upgrade():
    for table, columns in (
        ("users", (sa.Column("goal", sa.JSON()), sa.Column("photo_key", sa.String(64), unique=True),
                   sa.Column("photo_data", sa.LargeBinary()))),
        ("shop_items", (sa.Column("office_id", sa.Integer(), sa.ForeignKey("offices.id")),
                        sa.Column("merch", sa.JSON()))),
        ("shop_purchases", (sa.Column("delivery_status", sa.String(16)),)),
    ):
        for column in columns:
            op.add_column(table, column)
    op.alter_column("shop_purchases", "transaction_id", nullable=True)
    op.create_check_constraint("ck_shop_purchase_delivery", "shop_purchases",
                               "delivery_status IN ('pending','delivered','cancelled')")
    op.create_table("purchase_receipts", sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), primary_key=True),
                    sa.Column("key", sa.String(100), primary_key=True),
                    sa.Column("response", sa.JSON(), nullable=False))


def downgrade():
    connection = op.get_bind()
    if connection.execute(sa.text("SELECT EXISTS(SELECT 1 FROM shop_purchases WHERE transaction_id IS NULL)")).scalar():
        raise RuntimeError("Restore the pre-upgrade backup to roll back free merchandise orders")
    op.drop_table("purchase_receipts")
    op.drop_constraint("ck_shop_purchase_delivery", "shop_purchases")
    op.alter_column("shop_purchases", "transaction_id", nullable=False)
    op.drop_column("shop_purchases", "delivery_status")
    for table, fields in (("users", ("goal", "photo_key", "photo_data")), ("shop_items", ("office_id", "merch"))):
        for field in fields:
            op.drop_column(table, field)
