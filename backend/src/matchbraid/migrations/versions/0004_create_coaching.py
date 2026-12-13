"""Create coach-led decision drills and strategy playbook.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-13
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "decision_drills",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("data_mode", sa.String(16), nullable=False, server_default="synthetic"),
        sa.Column("game", sa.String(16), nullable=False),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("source_kind", sa.String(32), nullable=False),
        sa.Column("source_type", sa.String(32), nullable=False),
        sa.Column("source_id", sa.String(160), nullable=False),
        sa.Column("source_label", sa.String(160), nullable=False),
        sa.Column("source_version", sa.String(160), nullable=False),
        sa.Column("source_snapshot_json", sa.Text(), nullable=False),
        sa.Column("decision_index", sa.Integer(), nullable=False),
        sa.Column("visible_context", sa.Text(), nullable=False),
        sa.Column("decision_point", sa.Text(), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("responses_json", sa.Text(), nullable=False),
        sa.Column("coach_feedback", sa.Text(), nullable=False),
        sa.Column("discussion_notes", sa.Text(), nullable=False),
        sa.Column("workspace_links_json", sa.Text(), nullable=False),
        sa.Column("preparation_ids_json", sa.Text(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.String(32), nullable=False),
        sa.Column("updated_at", sa.String(32), nullable=False),
    )
    op.create_table(
        "drill_attempts",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column(
            "drill_id",
            sa.String(32),
            sa.ForeignKey("decision_drills.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("participant_name", sa.String(120), nullable=False),
        sa.Column("selected_response_id", sa.String(64), nullable=True),
        sa.Column("response_text", sa.Text(), nullable=False),
        sa.Column("created_at", sa.String(32), nullable=False),
    )
    op.create_table(
        "strategies",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("data_mode", sa.String(16), nullable=False, server_default="synthetic"),
        sa.Column("game", sa.String(16), nullable=False),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("category", sa.String(80), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("tags_json", sa.Text(), nullable=False),
        sa.Column("objectives_json", sa.Text(), nullable=False),
        sa.Column("execution_notes", sa.Text(), nullable=False),
        sa.Column("alternatives_json", sa.Text(), nullable=False),
        sa.Column("workspace_links_json", sa.Text(), nullable=False),
        sa.Column("finding_links_json", sa.Text(), nullable=False),
        sa.Column("drill_links_json", sa.Text(), nullable=False),
        sa.Column("map_annotations_json", sa.Text(), nullable=False),
        sa.Column("preparation_ids_json", sa.Text(), nullable=False),
        sa.Column("archived", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.String(32), nullable=False),
        sa.Column("updated_at", sa.String(32), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("strategies")
    op.drop_table("drill_attempts")
    op.drop_table("decision_drills")
