"""Bind workspaces/preparations to their data mode and saved-finding instances.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-12
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("workspaces") as batch:
        batch.add_column(sa.Column("data_mode", sa.String(16), nullable=False, server_default="synthetic"))
        batch.create_check_constraint("ck_workspaces_data_mode", "data_mode IN ('synthetic', 'grid_metadata')")
    with op.batch_alter_table("match_preparation_sessions") as batch:
        batch.add_column(sa.Column("data_mode", sa.String(16), nullable=False, server_default="synthetic"))
        batch.create_check_constraint(
            "ck_preparation_sessions_data_mode", "data_mode IN ('synthetic', 'grid_metadata')"
        )
    with op.batch_alter_table("saved_findings") as batch:
        batch.add_column(sa.Column("source_instance_id", sa.String(64), nullable=True))
        batch.add_column(sa.Column("presentation_instance_id", sa.String(64), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("saved_findings") as batch:
        batch.drop_column("presentation_instance_id")
        batch.drop_column("source_instance_id")
    with op.batch_alter_table("match_preparation_sessions") as batch:
        batch.drop_constraint("ck_preparation_sessions_data_mode", type_="check")
        batch.drop_column("data_mode")
    with op.batch_alter_table("workspaces") as batch:
        batch.drop_constraint("ck_workspaces_data_mode", type_="check")
        batch.drop_column("data_mode")
