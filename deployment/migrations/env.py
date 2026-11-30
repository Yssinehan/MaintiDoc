import os

from alembic import context
from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool

dsn = os.environ["DATABASE_URL"].replace("postgresql://", "postgresql+psycopg://", 1)
with create_engine(dsn, poolclass=NullPool).connect() as connection:
    context.configure(connection=connection, version_table="maintidoc_schema_version")
    with context.begin_transaction():
        context.run_migrations()
