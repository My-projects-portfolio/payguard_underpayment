"""Alembic settings: which database to change, and which tables it should have."""

from logging.config import fileConfig

from alembic import context

import payguard.db.models  # noqa: F401  (loads the 7 tables into Base.metadata)
from payguard.config import get_settings
from payguard.db.base import Base
from payguard.db.session import build_engine

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)


def run_migrations() -> None:
    """Connect to the database from config.py and apply the migrations."""
    engine = build_engine(get_settings().database_url)
    with engine.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=Base.metadata,
            render_as_batch=True,  # SQLite needs this to change existing tables
        )
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


run_migrations()
