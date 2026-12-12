"""Create match preparation, workspace links, and saved findings.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-12
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "match_preparation_sessions",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("game", sa.String(16), nullable=False),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("our_team", sa.String(80), nullable=False),
        sa.Column("opponent", sa.String(80), nullable=False),
        sa.Column("planned_match_date", sa.String(10), nullable=False),
        sa.Column("best_of", sa.Integer, nullable=False),
        sa.Column("coach_notes", sa.Text, nullable=False),
        sa.Column("historical_period", sa.String(160), nullable=False),
        sa.Column("tournament_context", sa.String(160), nullable=False),
        sa.Column("objectives_json", sa.Text, nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("revision", sa.Integer, nullable=False),
        sa.Column("brief_json", sa.Text, nullable=False),
        sa.Column("created_at", sa.String(32), nullable=False),
        sa.Column("updated_at", sa.String(32), nullable=False),
        sa.CheckConstraint("revision >= 1", name="ck_preparation_sessions_revision"),
        sa.CheckConstraint("best_of IN (1, 3, 5)", name="ck_preparation_sessions_best_of"),
        sa.CheckConstraint("status IN ('draft', 'ready')", name="ck_preparation_sessions_status"),
    )
    op.create_index(
        "ix_preparation_sessions_updated",
        "match_preparation_sessions",
        ["updated_at", "id"],
    )
    op.create_table(
        "match_preparation_workspace_links",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column(
            "session_id",
            sa.String(32),
            sa.ForeignKey("match_preparation_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "workspace_id",
            sa.String(32),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("role", sa.String(16), nullable=False),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("workspace_revision", sa.Integer, nullable=False),
        sa.Column("spec_digest", sa.String(71), nullable=False),
        sa.Column("scenario_id", sa.String(64), nullable=True),
        sa.Column("scenario_digest", sa.String(71), nullable=True),
        sa.Column("created_at", sa.String(32), nullable=False),
        sa.CheckConstraint("workspace_revision >= 1", name="ck_preparation_links_revision"),
    )
    op.create_index(
        "ix_preparation_links_session",
        "match_preparation_workspace_links",
        ["session_id", "created_at", "id"],
    )
    op.create_index(
        "ix_preparation_links_workspace",
        "match_preparation_workspace_links",
        ["workspace_id"],
    )
    op.create_table(
        "saved_findings",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column(
            "session_id",
            sa.String(32),
            sa.ForeignKey("match_preparation_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("evidence_ref", sa.String(43), nullable=False),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("classification", sa.String(48), nullable=False),
        sa.Column("note", sa.Text, nullable=False),
        sa.Column("snapshot_json", sa.Text, nullable=False),
        sa.Column("snapshot_digest", sa.String(71), nullable=False),
        sa.Column("created_at", sa.String(32), nullable=False),
    )
    op.create_index(
        "ix_saved_findings_session",
        "saved_findings",
        ["session_id", "created_at", "id"],
    )


def downgrade() -> None:
    op.drop_index("ix_saved_findings_session", table_name="saved_findings")
    op.drop_table("saved_findings")
    op.drop_index("ix_preparation_links_workspace", table_name="match_preparation_workspace_links")
    op.drop_index("ix_preparation_links_session", table_name="match_preparation_workspace_links")
    op.drop_table("match_preparation_workspace_links")
    op.drop_index("ix_preparation_sessions_updated", table_name="match_preparation_sessions")
    op.drop_table("match_preparation_sessions")
