"""Alembic environment. Runs against a connection supplied by `matchbraid.db.upgrade_to_head`,
or, for CLI use, against the database configured by MATCHBRAID_APP_DB."""

from __future__ import annotations

from alembic import context

from matchbraid.config import Settings
from matchbraid.db import create_app_engine

connection = context.config.attributes.get("connection")

if connection is not None:
    context.configure(connection=connection, render_as_batch=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = create_app_engine(Settings.from_env().app_db)
    with engine.begin() as cli_connection:
        context.configure(connection=cli_connection, render_as_batch=True)
        with context.begin_transaction():
            context.run_migrations()
