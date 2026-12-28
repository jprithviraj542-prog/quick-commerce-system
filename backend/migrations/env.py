from logging.config import fileConfig

from alembic import context

from backend.app import models  # noqa: F401  (registers the tables)
from backend.app.database import Base, engine

if context.config.config_file_name:
    fileConfig(context.config.config_file_name, disable_existing_loggers=False)

# One transaction for everything: if any step fails, the database stays as it was
with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
