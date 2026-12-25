"""alerts

Revision ID: 3d26558ab3ef
Revises:
Create Date: 2026-12-25 20:47:28.058758

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "3d26558ab3ef"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "alert_settings",
        sa.Column("settings", postgresql.JSONB(), nullable=False),
        sa.Column("changed_by", sa.String(length=80), nullable=False),
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "checks",
        sa.Column("began_at", sa.DateTime(), nullable=False),
        sa.Column("problem", sa.String(length=40), nullable=True),
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("began_at"),
    )
    op.create_table(
        "deliveries",
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("problem", sa.String(length=40), nullable=True),
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "signups",
        sa.Column("app", sa.String(length=40), nullable=False),
        sa.Column("account", sa.String(length=80), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("details", postgresql.JSONB(), nullable=True),
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("app", "account", name="uq_signups_account"),
        sa.UniqueConstraint("number"),
    )
    op.create_table(
        "spikes",
        sa.Column("project", sa.String(length=100), nullable=False),
        sa.Column("kind", sa.String(length=10), nullable=False),
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_spikes_project_kind", "spikes", ["project", "kind"], unique=False
    )
    op.create_table(
        "traffic",
        sa.Column("project", sa.String(length=100), nullable=False),
        sa.Column("began_at", sa.DateTime(), nullable=False),
        sa.Column("requests", sa.Integer(), nullable=False),
        sa.Column("errors", sa.Integer(), nullable=False),
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("project", "began_at", name="uq_traffic_project_began_at"),
    )
    op.create_index("ix_traffic_began_at", "traffic", ["began_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_traffic_began_at", table_name="traffic")
    op.drop_table("traffic")
    op.drop_index("ix_spikes_project_kind", table_name="spikes")
    op.drop_table("spikes")
    op.drop_table("signups")
    op.drop_table("deliveries")
    op.drop_table("checks")
    op.drop_table("alert_settings")
