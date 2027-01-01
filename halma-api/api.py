"""HTTP API for Halma. Run with: uv run uvicorn api:app

Every move is saved in a database, and the games in use are also kept in memory, so run a single
process.
"""

import asyncio
import logging
import os
import random
import secrets
from collections.abc import Iterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field

import accounts
from accounts import UserDep, hash_token, same_origin
from errors import ApiError, Problem
from halma import Halma, IllegalMove, Move, label, parse
from scores import Score, score
from storage import SavedAction, SavedGame, SavedSeat, Storage
from strategies import DEFAULT, STRATEGIES, Strategy, create

KEEPALIVE_SECONDS = 15
GAMES_PER_PAGE = 20
EMPTY_CORNER = "Empty corner"
# Before each move of an automated player, so that people can follow the game
BOT_PAUSE_SECONDS = float(os.environ.get("HALMA_BOT_PAUSE", "0.6"))
log = logging.getLogger("uvicorn.error")
WEB_PAGES = Path(__file__).parent.parent / "halma_web" / "dist"

SquareName = Annotated[str, Field(pattern=r"^[a-p]([1-9]|1[0-6])$", examples=["c3"])]


# Requests and responses


class NewGame(BaseModel):
    model_config = ConfigDict(extra="forbid")
    size: Literal[8, 10, 16] = 16
    players: Literal[2, 4] = 2
    teams: bool = Field(False, description="4 players only: seats 1 and 3 against 2 and 4")
    home_deadline: int | None = Field(
        None, ge=1, description="Lose if a piece is in your home camp after this many of your moves"
    )
    empty_seat: int | None = Field(
        None, ge=1, le=4, description="4 players without teams only: nobody plays this seat"
    )


class NewPlayer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(
        min_length=1, max_length=40, description="An account plays under its own name instead"
    )
    automated: bool = Field(False, description="The server plays this seat")
    strategy: str | None = Field(None, description="Of an automated player, from /api/strategies")
    level: str | None = Field(None, description="Of an automated player, one that its strategy has")
    seat: int | None = Field(None, ge=1, le=4, description="An open seat; the first one if left out")


class NewMove(BaseModel):
    model_config = ConfigDict(extra="forbid")
    turn: int = Field(description="The game's current turn number; makes retries safe")
    from_: SquareName = Field(alias="from")
    to: SquareName


class PathOut(BaseModel):
    from_: SquareName = Field(alias="from")
    to: SquareName
    path: list[SquareName] = Field(description="Start, every landing square, end")


class MoveOut(PathOut):
    turn: int
    seat: int


class PlayerOut(BaseModel):
    seat: int
    name: str | None = Field(description="null while the seat is open")
    automated: bool = Field(description="true if the server plays this seat")
    strategy: str | None = Field(description="null for a person, like the level")
    level: str | None
    active: bool = Field(description="false once the player has resigned or been eliminated")
    home: list[SquareName]
    target: list[SquareName]
    pieces: list[SquareName]


class ResultOut(BaseModel):
    winners: list[int] = Field(description="Winning seats; empty if nobody can move")
    reason: Literal["camp_filled", "resignation", "home_deadline", "no_moves"]


class GameOut(BaseModel):
    id: str
    status: Literal["waiting", "playing", "finished"]
    size: int
    teams: bool
    home_deadline: int | None
    turn: int
    to_move: int | None = Field(description="Seat to move; null unless status is playing")
    players: list[PlayerOut]
    last_move: MoveOut | None
    result: ResultOut | None


class Joined(BaseModel):
    seat: int
    token: str | None = Field(
        description="Secret for this seat. Shown once. null for an automated player, and if you "
        "are logged in: then the seat belongs to your account"
    )
    game: GameOut


class SeatOut(BaseModel):
    seat: int | None = Field(description="null if you are not playing in this game")


class YourGame(BaseModel):
    seat: int = Field(description="Your seat")
    played_at: datetime = Field(description="When the last move was made")
    game: GameOut


class YourGames(BaseModel):
    games: list[YourGame]
    more: bool = Field(description="true if there are games after these")


class StepOut(BaseModel):
    seat: int
    path: list[SquareName] | None = Field(description="null for a resignation")
    cleared: list[int] = Field(description="Seats whose pieces left the board in this step")


class ReplayOut(BaseModel):
    game: GameOut = Field(description="The position after the last step")
    steps: list[StepOut] = Field(description="From the start, where every piece is at home")


class StrategyOut(BaseModel):
    id: str
    title: str
    description: str
    levels: list[str] = Field(description="From weak to strong")
    default_level: str


class ScoreOut(BaseModel):
    place: int
    name: str
    rating: int
    won: int
    lost: int


class RatingOut(BaseModel):
    seat: int
    before: int
    after: int


# Games in use


@dataclass
class Room:
    id: str
    halma: Halma
    seats: dict[int, SavedSeat] = field(default_factory=dict)  # the ones that are taken
    bots: dict[int, Strategy] = field(default_factory=dict)
    bot_task: asyncio.Task | None = None
    actions: int = 0  # saved moves and resignations
    version: int = 1
    changed: asyncio.Condition = field(default_factory=asyncio.Condition)

    @property
    def open_seats(self) -> list[int]:
        return [seat for seat in self.halma.seats if seat not in self.seats]

    @property
    def status(self) -> str:
        if self.halma.result:
            return "finished"
        return "waiting" if self.open_seats else "playing"

    @property
    def bot_to_move(self) -> bool:
        """Automated players stop once every person has left, so no game runs on unattended."""
        people = self.halma.active - self.bots.keys()
        return self.status == "playing" and bool(people) and self.halma.to_move in self.bots

    async def publish(self) -> None:
        async with self.changed:
            self.version += 1
            self.changed.notify_all()


rooms: dict[str, Room] = {}


def replay(saved: SavedGame) -> Iterator[Halma]:
    """Play a saved game again. Gives the same object at the start and after every action."""
    halma = Halma(saved.size, saved.players, saved.teams, saved.home_deadline, saved.first)
    yield halma
    for action in saved.actions:
        if action.start is None:
            halma.resign(action.seat)
        else:
            halma.move(parse(action.start), parse(action.end))
        yield halma


def restore(saved: SavedGame) -> Room:
    """A saved game, up to where it was."""
    *_, halma = replay(saved)
    return Room(
        id=saved.id,
        halma=halma,
        seats={seat.seat: seat for seat in saved.seats},
        bots={seat.seat: bot_for(seat) for seat in saved.seats if seat.automated},
        actions=len(saved.actions),
    )


def bot_for(seat: SavedSeat) -> Strategy:
    try:
        return create(seat.strategy, seat.level)
    except ValueError as error:  # the strategy has been removed since
        log.warning("Game %s goes on with the default strategy. %s", seat.game_id, error)
        return create()


# Changes are made to a copy and saved before it is used, so that a failure leaves the game as it was


def play(room: Room, start: str, end: str) -> None:
    """Make a move for the seat whose turn it is."""
    after = room.halma.copy()
    after.move(parse(start), parse(end))  # refuses an illegal move
    save_action(room, after, room.halma.to_move, start, end)


def leave(room: Room, seat: int) -> None:
    after = room.halma.copy()
    after.resign(seat)
    save_action(room, after, seat)


def save_action(
    room: Room, after: Halma, seat: int, start: str | None = None, end: str | None = None
) -> None:
    action = SavedAction(
        game_id=room.id, number=room.actions + 1, seat=seat, start=start, end=end
    )
    app.state.storage.add_action(action, after.result.winners if after.result else None)
    room.halma = after
    room.actions += 1


def names(squares) -> list[str]:
    return [label(square) for square in sorted(squares)]


def path_out(path) -> dict:
    squares = [label(square) for square in path]
    return {"from": squares[0], "to": squares[-1], "path": squares}


def move_out(move: Move) -> MoveOut:
    return MoveOut(turn=move.turn, seat=move.seat, **path_out(move.path))


def game_out(room: Room) -> GameOut:
    halma = room.halma
    return GameOut(
        id=room.id,
        status=room.status,
        size=halma.size,
        teams=halma.teams,
        home_deadline=halma.home_deadline,
        turn=halma.turn,
        to_move=halma.to_move if room.status == "playing" else None,
        players=[
            PlayerOut(
                seat=seat,
                name=room.seats[seat].name if seat in room.seats else None,
                automated=seat in room.bots,
                strategy=room.bots[seat].id if seat in room.bots else None,
                level=room.bots[seat].level if seat in room.bots else None,
                active=seat in halma.active,
                home=names(halma.home[seat]),
                target=names(halma.target[seat]),
                pieces=names(halma.pieces[seat]),
            )
            for seat in halma.seats
        ],
        last_move=move_out(halma.history[-1]) if halma.history else None,
        result=vars(halma.result) if halma.result else None,
    )


# Automated players


async def announce(room: Room) -> None:
    """Tell everyone watching about a change, and let the automated players respond to it."""
    await room.publish()
    start_bots(room)


def start_bots(room: Room) -> None:
    """Let the automated players move if it is their turn and they are not at it already."""
    if room.bot_to_move and (room.bot_task is None or room.bot_task.done()):
        room.bot_task = asyncio.create_task(play_bots(room))


async def play_bots(room: Room) -> None:
    """Play automated moves until a person is to move or the game ends."""
    while room.bot_to_move:
        halma, bot = room.halma, room.bots[room.halma.to_move]
        pause = asyncio.create_task(asyncio.sleep(BOT_PAUSE_SECONDS))
        try:
            # In a thread, because a strategy can take its time, and other games must go on
            path = await asyncio.to_thread(bot.choose, halma.copy())
            halma.find_path(path[0], path[-1])
        except Exception:
            log.exception("The strategy %s (%s) failed in game %s", bot.id, bot.level, room.id)
            path = create().choose(halma.copy())
        await pause
        if room.halma is halma:  # otherwise someone resigned in the meantime
            play(room, label(path[0]), label(path[-1]))
            await room.publish()


# Shared checks


async def find_room(game_id: str) -> Room:
    if game_id not in rooms:
        saved = app.state.storage.load(game_id)
        if saved is None:
            raise ApiError(404, "game_not_found", f"No game {game_id}")
        rooms[game_id] = restore(saved)
    start_bots(rooms[game_id])  # the server may have stopped during their turn
    return rooms[game_id]


async def find_seat(
    room: Annotated[Room, Depends(find_room)],
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))],
    user: UserDep,
) -> int | None:
    """The seat that the token is for or, without a token, the seat of your account."""
    given = hash_token(credentials.credentials) if credentials else None
    for seat in room.seats.values():
        if given and seat.token_hash and secrets.compare_digest(seat.token_hash, given):
            return seat.seat
        if not given and user and seat.user_id == user.id:
            return seat.seat
    return None


async def require_seat(seat: Annotated[int | None, Depends(find_seat)]) -> int:
    if seat is None:
        raise ApiError(
            401, "invalid_token", "Send the token you got when joining this game, or log in"
        )
    return seat


def require_playing(room: Room) -> None:
    if room.status == "waiting":
        raise ApiError(409, "game_not_started", "Waiting for players to join")
    if room.status == "finished":
        raise ApiError(409, "game_over", "This game is finished")


RoomDep = Annotated[Room, Depends(find_room)]
SeatDep = Annotated[int, Depends(require_seat)]


# Endpoints


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.storage = Storage()
    yield
    rooms.clear()
    app.state.storage.close()


app = FastAPI(
    title="Halma API",
    version="1.0.0",
    lifespan=lifespan,
    responses={"4XX": {"model": Problem, "description": "Error with a stable `code`"}},
)
router = APIRouter(prefix="/api")


@app.exception_handler(ApiError)
async def on_api_error(request: Request, error: ApiError):
    return JSONResponse({"code": error.code, "detail": error.detail}, error.status)


@app.exception_handler(RequestValidationError)
async def on_invalid_request(request: Request, error: RequestValidationError):
    first = error.errors()[0]
    where = ".".join(str(part) for part in first["loc"])
    return JSONResponse({"code": "invalid_request", "detail": f"{where}: {first['msg']}"}, 422)


@router.post("/games", status_code=201)
async def create_game(body: NewGame) -> GameOut:
    """Set up a board with open seats. Who moves first is random."""
    empty = body.empty_seat
    if empty and (body.players != 4 or body.teams):
        raise ApiError(422, "invalid_settings", "An empty seat needs 4 players and no teams")
    first = random.choice([seat for seat in range(1, body.players + 1) if seat != empty])
    saved = SavedGame(
        id=secrets.token_urlsafe(8), first=first, **body.model_dump(exclude={"empty_seat"})
    )
    if empty:  # taken by nobody, who leaves at once
        saved.seats = [SavedSeat(seat=empty, name=EMPTY_CORNER, automated=False)]
        saved.actions = [SavedAction(number=1, seat=empty)]
    try:
        room = restore(saved)
    except ValueError as error:
        raise ApiError(422, "invalid_settings", str(error))
    app.state.storage.add(saved)
    rooms[room.id] = room
    return game_out(room)


@router.get("/games")
async def get_your_games(user: UserDep, offset: Annotated[int, Query(ge=0)] = 0) -> YourGames:
    """The games of your account, last played first."""
    if user is None:
        raise ApiError(401, "login_needed", "Log in to see your games")
    found = app.state.storage.games_of(user.id, offset, GAMES_PER_PAGE + 1)
    games = []
    for game_id, seat, played_at in found[:GAMES_PER_PAGE]:
        game = game_out(await find_room(game_id))
        games.append(YourGame(seat=seat, played_at=played_at, game=game))
        await asyncio.sleep(0)  # let others play while this opens old games
    return YourGames(games=games, more=len(found) > GAMES_PER_PAGE)


@router.post("/games/{game_id}/players", status_code=201)
async def join_game(room: RoomDep, body: NewPlayer, user: UserDep) -> Joined:
    """Take an open seat. The game starts when the last seat fills.

    If you are logged in, the seat belongs to your account, which can have one seat in a game.
    """
    if room.status != "waiting":
        raise ApiError(409, "game_full", "Every seat is taken")
    number = body.seat or room.open_seats[0]
    if number not in room.halma.seats:
        raise ApiError(422, "invalid_request", f"This game has no seat {number}")
    if number in room.seats:
        raise ApiError(409, "seat_taken", "Someone else has just taken this seat")
    seat = SavedSeat(game_id=room.id, seat=number, name=body.name, automated=False)
    token = None
    if not body.automated and (body.strategy or body.level):
        raise ApiError(422, "invalid_settings", "Only an automated player has a strategy")
    if body.automated:
        if room.halma.active == room.bots.keys() | {number}:
            raise ApiError(409, "person_needed", "At least one seat has to be for a person")
        try:
            bot = create(body.strategy, body.level)
        except ValueError as error:
            raise ApiError(422, "invalid_settings", str(error))
        seat.automated, seat.strategy, seat.level = True, bot.id, bot.level
    elif user:
        if any(taken.user_id == user.id for taken in room.seats.values()):
            raise ApiError(409, "already_joined", "You already have a seat in this game")
        seat.name, seat.user_id = user.name, user.id
    else:
        token = secrets.token_urlsafe(24)
        seat.token_hash = hash_token(token)
    app.state.storage.add(seat)
    room.seats[number] = seat
    if seat.automated:
        room.bots[number] = bot
    joined = Joined(seat=number, token=token, game=game_out(room))
    await announce(room)
    return joined


@router.get("/games/{game_id}")
async def get_game(room: RoomDep) -> GameOut:
    """The whole position. Enough to draw the board."""
    return game_out(room)


@router.get("/games/{game_id}/seat")
async def get_seat(seat: Annotated[int | None, Depends(find_seat)]) -> SeatOut:
    """Which seat is yours, by your token or your account."""
    return SeatOut(seat=seat)


@router.delete("/games/{game_id}/seat")
async def give_seat_back(room: RoomDep, seat: SeatDep) -> GameOut:
    """Open your seat again. Once the game has started, you can only resign."""
    if room.status != "waiting":
        raise ApiError(409, "game_started", "The game has started")
    app.state.storage.remove_seat(room.id, seat)
    del room.seats[seat]
    state = game_out(room)
    await announce(room)
    return state


@router.get("/games/{game_id}/legal-moves")
async def get_legal_moves(
    room: RoomDep, origin: Annotated[SquareName | None, Query(alias="from")] = None
) -> list[PathOut]:
    """Moves open to the seat whose turn it is, optionally for one piece."""
    require_playing(room)
    paths = room.halma.legal_paths(room.halma.to_move)
    return [PathOut(**path_out(p)) for p in paths if origin is None or label(p[0]) == origin]


@router.get("/games/{game_id}/moves")
async def get_moves(room: RoomDep) -> list[MoveOut]:
    """Every move so far, oldest first."""
    return [move_out(move) for move in room.halma.history]


@router.get("/games/{game_id}/replay")
async def get_replay(room: RoomDep) -> ReplayOut:
    """Every move and resignation so far, with what it changed on the board."""
    saved = app.state.storage.load(room.id)
    halmas = replay(saved)
    on_board = {seat for seat, pieces in next(halmas).pieces.items() if pieces}
    steps = []
    for action, halma in zip(saved.actions, halmas):
        cleared = {seat for seat in on_board if not halma.pieces[seat]}
        on_board -= cleared
        path = None if action.start is None else path_out(halma.history[-1].path)["path"]
        steps.append(StepOut(seat=action.seat, path=path, cleared=sorted(cleared)))
    return ReplayOut(game=game_out(room), steps=steps)


@router.get("/games/{game_id}/ratings")
async def get_ratings(room: RoomDep) -> list[RatingOut]:
    """How this game changed the ratings of its players. Empty if it does not count, or not yet."""
    results = app.state.storage.results()
    if room.id not in results:
        return []
    earlier = list(results)[: list(results).index(room.id)]
    before = score(results[game_id] for game_id in earlier)
    after = score(results[game_id] for game_id in [*earlier, room.id])
    return [
        RatingOut(
            seat=number,
            before=round(before.get(seat.user_id, Score()).rating),
            after=round(after[seat.user_id].rating),
        )
        for number, seat in sorted(room.seats.items())
        if seat.user_id
    ]


@router.get("/strategies")
async def get_strategies() -> list[StrategyOut]:
    """How automated players can play. The first is the default."""
    return [
        StrategyOut(
            id=each.id,
            title=each.title,
            description=each.description,
            levels=list(each.levels),
            default_level=each.default_level,
        )
        for each in sorted(STRATEGIES.values(), key=lambda each: (each.id != DEFAULT, each.title))
    ]


@router.get("/scores")
async def get_scores() -> list[ScoreOut]:
    """Everyone who finished a game in which all players have an account, the best first."""
    names = app.state.storage.user_names()
    scores = score(app.state.storage.results().values())
    ratings = [round(each.rating) for each in scores.values()]
    listed = [
        ScoreOut(
            place=1 + sum(rating > round(each.rating) for rating in ratings),
            name=names[user_id],
            rating=round(each.rating),
            won=each.won,
            lost=each.lost,
        )
        for user_id, each in scores.items()
    ]
    return sorted(listed, key=lambda each: (each.place, each.name))


@router.post("/games/{game_id}/moves", status_code=201)
async def play_move(room: RoomDep, seat: SeatDep, body: NewMove) -> GameOut:
    """Move one piece. The server finds the route, including chains of jumps."""
    require_playing(room)
    halma = room.halma
    if body.turn != halma.turn:
        raise ApiError(409, "stale_turn", f"The game is at turn {halma.turn}, not {body.turn}")
    if seat != halma.to_move:
        raise ApiError(409, "not_your_turn", f"Seat {halma.to_move} is to move")
    try:
        play(room, body.from_, body.to)
    except IllegalMove as error:
        raise ApiError(422, "illegal_move", str(error))
    state = game_out(room)
    await announce(room)
    return state


@router.post("/games/{game_id}/resign")
async def resign(room: RoomDep, seat: SeatDep) -> GameOut:
    """Leave the game. In team play this ends it for your team."""
    require_playing(room)
    if seat not in room.halma.active:
        raise ApiError(409, "already_out", "You are already out of this game")
    leave(room, seat)
    state = game_out(room)
    await announce(room)
    return state


@router.get("/games/{game_id}/events", response_class=StreamingResponse)
async def stream_events(room: RoomDep):
    """Server-Sent Events: the game now, then again after every change."""

    async def events():
        sent = 0
        while True:
            if room.version > sent:
                sent = room.version
                yield f"id: {sent}\nevent: game\ndata: {game_out(room).model_dump_json(by_alias=True)}\n\n"
                if room.status == "finished":
                    return
            try:
                async with asyncio.timeout(KEEPALIVE_SECONDS):
                    async with room.changed:
                        await room.changed.wait_for(lambda: room.version > sent)
            except TimeoutError:
                yield ": keepalive\n\n"

    return StreamingResponse(
        events(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"}
    )


for part in (accounts.router, router):
    app.include_router(part, dependencies=[Depends(same_origin)])
if WEB_PAGES.is_dir():  # built with npm run build in halma_web
    app.frontend("/", directory=WEB_PAGES)
