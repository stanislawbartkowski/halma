"""Saves games in a database. It knows nothing about the rules or the web.

A game is saved as its settings, its seats, and every move and resignation in order. Playing those
again gives the position, so the position itself is not saved.
"""

import os
from datetime import datetime, timezone
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, ForeignKey, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship, selectinload

HERE = Path(__file__).parent
DATABASE_URL = os.environ.get("HALMA_DATABASE_URL", f"sqlite:///{HERE / 'halma.db'}")


def now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    """After changing a table, add a migration: see the README."""


class SavedGame(Base):
    __tablename__ = "games"

    id: Mapped[str] = mapped_column(primary_key=True)
    size: Mapped[int]
    players: Mapped[int]
    teams: Mapped[bool]
    home_deadline: Mapped[int | None]
    first: Mapped[int]  # the seat that moves first
    created_at: Mapped[datetime] = mapped_column(default=now)  # UTC

    seats: Mapped[list["SavedSeat"]] = relationship(order_by="SavedSeat.seat")
    actions: Mapped[list["SavedAction"]] = relationship(order_by="SavedAction.number")


class SavedSeat(Base):
    """A seat that someone has taken."""

    __tablename__ = "seats"

    game_id: Mapped[str] = mapped_column(ForeignKey("games.id"), primary_key=True)
    seat: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    automated: Mapped[bool]
    token_hash: Mapped[str | None]  # None for an automated player


class SavedAction(Base):
    """A move, or a resignation if it has no squares.

    The number counts the actions of a game from 1. As part of the key, it also keeps two servers
    from playing on in the same game.
    """

    __tablename__ = "actions"

    game_id: Mapped[str] = mapped_column(ForeignKey("games.id"), primary_key=True)
    number: Mapped[int] = mapped_column(primary_key=True)
    seat: Mapped[int]
    start: Mapped[str | None]
    end: Mapped[str | None]
    at: Mapped[datetime] = mapped_column(default=now)  # UTC


class Storage:
    """The database, created or brought up to date when it is opened."""

    def __init__(self) -> None:
        self.engine = connect(DATABASE_URL)
        config = Config()
        config.set_main_option("script_location", str(HERE / "migrations").replace("%", "%%"))
        with self.engine.begin() as connection:
            config.attributes["connection"] = connection
            command.upgrade(config, "head")

    def add(self, record: Base) -> None:
        with Session(self.engine) as session, session.begin():
            session.add(record)

    def load(self, game_id: str) -> SavedGame | None:
        everything = selectinload(SavedGame.seats), selectinload(SavedGame.actions)
        with Session(self.engine) as session:
            return session.get(SavedGame, game_id, options=everything)

    def close(self) -> None:
        self.engine.dispose()


def connect(url: str) -> Engine:
    engine = create_engine(url)
    if engine.dialect.name == "sqlite":

        @event.listens_for(engine, "connect")
        def set_up(connection, _) -> None:
            connection.execute("PRAGMA foreign_keys = ON")
            # Write to a log first, which makes saving a move fast
            connection.execute("PRAGMA journal_mode = WAL")
            connection.execute("PRAGMA synchronous = NORMAL")

    return engine
