"""Accounts"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("name_key", sa.String(), nullable=False),
        sa.Column("password_hash", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name_key"),
    )
    op.create_table(
        "sessions",
        sa.Column("token_hash", sa.String(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("token_hash"),
    )
    with op.batch_alter_table("seats") as seats:
        seats.add_column(sa.Column("user_id", sa.Integer(), nullable=True))
        seats.create_foreign_key("fk_seats_user_id", "users", ["user_id"], ["id"])


def downgrade() -> None:
    with op.batch_alter_table("seats") as seats:
        seats.drop_constraint("fk_seats_user_id", type_="foreignkey")
        seats.drop_column("user_id")
    op.drop_table("sessions")
    op.drop_table("users")
