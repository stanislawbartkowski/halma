"""Alembic runs this for every command, and the server runs it when it starts."""

from alembic import context

from storage import DATABASE_URL, Base, connect


def migrate(connection) -> None:
    # Batch mode, because SQLite can hardly change an existing table
    context.configure(connection=connection, target_metadata=Base.metadata, render_as_batch=True)
    with context.begin_transaction():
        context.run_migrations()


if "connection" in context.config.attributes:  # from Storage
    migrate(context.config.attributes["connection"])
else:  # from the alembic command
    with connect(DATABASE_URL).connect() as connection:
        migrate(connection)
