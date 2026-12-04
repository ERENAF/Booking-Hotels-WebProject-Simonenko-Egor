
"""Add users and ownership

Revision ID: 3ced18bfac3d
Revises: a2a44568248b
Create Date: 2026-12-04 12:46:47.301796
"""

from alembic import op
import sqlalchemy as sa


revision = "3ced18bfac3d"
down_revision = "a2a44568248b"
branch_labels = None
depends_on = None


def upgrade():

    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("username", sa.String(100), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("role", sa.String(20), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("username")
    )

    with op.batch_alter_table("bookings", schema=None) as batch_op:

        batch_op.add_column(
            sa.Column("owner_id", sa.Integer(), nullable=True)
        )

        batch_op.create_index(
            batch_op.f("ix_bookings_owner_id"),
            ["owner_id"],
            unique=False
        )

        batch_op.create_foreign_key(
            "fk_bookings_owner_id",
            "users",
            ["owner_id"],
            ["id"]
        )

    with op.batch_alter_table("rooms", schema=None) as batch_op:

        batch_op.add_column(
            sa.Column("owner_id", sa.Integer(), nullable=True)
        )

        batch_op.create_index(
            batch_op.f("ix_rooms_owner_id"),
            ["owner_id"],
            unique=False
        )

        batch_op.create_foreign_key(
            "fk_rooms_owner_id",
            "users",
            ["owner_id"],
            ["id"]
        )


def downgrade():

    with op.batch_alter_table("rooms", schema=None) as batch_op:

        batch_op.drop_constraint(
            "fk_rooms_owner_id",
            type_="foreignkey"
        )

        batch_op.drop_index(
            batch_op.f("ix_rooms_owner_id")
        )

        batch_op.drop_column("owner_id")

    with op.batch_alter_table("bookings", schema=None) as batch_op:

        batch_op.drop_constraint(
            "fk_bookings_owner_id",
            type_="foreignkey"
        )

        batch_op.drop_index(
            batch_op.f("ix_bookings_owner_id")
        )

        batch_op.drop_column("owner_id")

    op.drop_table("users")
