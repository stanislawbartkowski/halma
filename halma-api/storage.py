"""Saves games and accounts in a database. It knows nothing about the rules or the web.

A game is saved as its settings, its seats, and every move and resignation in order. Playing those
again gives the position, so the position itself is not saved. Who won is saved too, for the scores.
"""

import os
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import (
    Connection,
    Engine,
    ForeignKey,
    create_engine,
    delete,
    event,
    func,
    select,
    update,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship, selectinload

HERE = Path(__file__).parent
DATABASE_URL = os.environ.get("HALMA_DATABASE_URL", f"sqlite:///{HERE / 'halma.db'}")


def now() -> datetime:
    return datetime.now(timezone.utc)


def name_key(name: str) -> str:
    """The same for names that look alike, such as Ann and ann, which cannot both be taken."""
    return unicodedata.normalize("NFKC", name.strip()).casefold()


class Base(DeclarativeBase):
    """After changing a table, add a migration: see the README."""


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    name_key: Mapped[str] = mapped_column(unique=True)
    password_hash: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(default=now)  # UTC


class LoginSession(Base):
    """A browser in which someone is logged in."""

    __tablename__ = "sessions"

    token_hash: Mapped[str] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    expires_at: Mapped[datetime]  # UTC


class SavedGame(Base):
    __tablename__ = "games"

    id: Mapped[str] = mapped_column(primary_key=True)
    size: Mapped[int]
    players: Mapped[int]
    teams: Mapped[bool]
    home_deadline: Mapped[int | None]
    first: Mapped[int]  # the seat that moves first
    created_at: Mapped[datetime] = mapped_column(default=now)  # UTC
    finished_at: Mapped[datetime | None]  # UTC

    seats: Mapped[list["SavedSeat"]] = relationship(order_by="SavedSeat.seat")
    actions: Mapped[list["SavedAction"]] = relationship(order_by="SavedAction.number")


class SavedSeat(Base):
    """A seat that someone has taken."""

    __tablename__ = "seats"

    game_id: Mapped[str] = mapped_column(ForeignKey("games.id"), primary_key=True)
    seat: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    automated: Mapped[bool]
    strategy: Mapped[str | None]  # only for an automated player, like its level
    level: Mapped[str | None]
    token_hash: Mapped[str | None]  # only for a guest
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", name="fk_seats_user_id"))
    won: Mapped[bool | None]  # null until the game is over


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
        with self.engine.begin() as connection:
            command.upgrade(migrations(connection), "head")

    def add(self, record: Base) -> None:
        with Session(self.engine, expire_on_commit=False) as session, session.begin():
            session.add(record)

    def add_action(self, action: SavedAction, winners: list[int] | None) -> None:
        """Save a move or a resignation and, if it ends the game, the seats that won."""
        with Session(self.engine) as session, session.begin():
            session.add(action)
            if winners is not None:
                game, seats = SavedGame.id == action.game_id, SavedSeat.game_id == action.game_id
                session.execute(update(SavedGame).where(game).values(finished_at=now()))
                session.execute(
                    update(SavedSeat).where(seats).values(won=SavedSeat.seat.in_(winners))
                )

    def results(self) -> dict[str, dict[int, bool]]:
        """The games that count for the scores, in the order in which they ended.

        For each, its accounts and whether they won. Games with a guest or an automated player do not
        count, nor do games that nobody won.
        """
        others = SavedSeat.automated | SavedSeat.token_hash.is_not(None)
        query = (
            select(SavedSeat.game_id, SavedSeat.user_id, SavedSeat.won)
            .join(SavedGame, SavedGame.id == SavedSeat.game_id)
            .where(
                SavedSeat.user_id.is_not(None),  # leaves out an empty corner
                SavedGame.id.in_(select(SavedSeat.game_id).where(SavedSeat.won)),
                SavedGame.id.not_in(select(SavedSeat.game_id).where(others)),
            )
            .order_by(SavedGame.finished_at, SavedGame.id)
        )
        results = {}
        with Session(self.engine) as session:
            for game_id, user_id, won in session.execute(query):
                results.setdefault(game_id, {})[user_id] = won
        return results

    def user_names(self) -> dict[int, str]:
        with Session(self.engine) as session:
            return {id: name for id, name in session.execute(select(User.id, User.name))}

    def find_user(self, name: str) -> User | None:
        with Session(self.engine) as session:
            return session.scalar(select(User).where(User.name_key == name_key(name)))

    def user_of_session(self, token_hash: str) -> User | None:
        query = select(User).join(LoginSession, LoginSession.user_id == User.id)
        with Session(self.engine) as session:
            return session.scalar(
                query.where(LoginSession.token_hash == token_hash, LoginSession.expires_at > now())
            )

    def end_session(self, token_hash: str) -> None:
        """Log out, and clear away the sessions that have expired."""
        with Session(self.engine) as session, session.begin():
            session.execute(
                delete(LoginSession).where(
                    (LoginSession.token_hash == token_hash) | (LoginSession.expires_at <= now())
                )
            )

    def change_password(self, user_id: int, password_hash: str) -> None:
        """Also logs the account out everywhere."""
        with Session(self.engine) as session, session.begin():
            session.execute(
                update(User).where(User.id == user_id).values(password_hash=password_hash)
            )
            session.execute(delete(LoginSession).where(LoginSession.user_id == user_id))

    def remove_seat(self, game_id: str, seat: int) -> None:
        with Session(self.engine) as session, session.begin():
            session.execute(
                delete(SavedSeat).where(SavedSeat.game_id == game_id, SavedSeat.seat == seat)
            )

    def load(self, game_id: str) -> SavedGame | None:
        everything = selectinload(SavedGame.seats), selectinload(SavedGame.actions)
        with Session(self.engine) as session:
            return session.get(SavedGame, game_id, options=everything)

    def games_of(self, user_id: int, offset: int, limit: int) -> list[tuple[str, int, datetime]]:
        """The games of an account, last played first: the id, the seat and when it was played."""
        played_at = func.coalesce(func.max(SavedAction.at), SavedGame.created_at)
        query = (
            select(SavedGame.id, SavedSeat.seat, played_at)
            .join(SavedSeat, SavedSeat.game_id == SavedGame.id)
            .outerjoin(SavedAction, SavedAction.game_id == SavedGame.id)
            .where(SavedSeat.user_id == user_id)
            .group_by(SavedGame.id, SavedSeat.seat)
            .order_by(played_at.desc(), SavedGame.id)
        )
        with Session(self.engine) as session:
            rows = session.execute(query.offset(offset).limit(limit)).all()
        return [(game_id, seat, at.replace(tzinfo=timezone.utc)) for game_id, seat, at in rows]

    def close(self) -> None:
        self.engine.dispose()


def migrations(connection: Connection) -> Config:
    """What Alembic needs to change the tables over this connection."""
    config = Config()
    config.set_main_option("script_location", str(HERE / "migrations").replace("%", "%%"))
    config.attributes["connection"] = connection
    return config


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
