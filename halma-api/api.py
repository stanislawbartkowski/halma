"""HTTP API for Halma. Run with: uv run uvicorn api:app

Every move is saved in a database, and the games in use are also kept in memory, so run a single
process.
"""

import asyncio
import os
import secrets
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field

from automated_player import AutomatedPlayer
from halma import Halma, IllegalMove, Move, label, parse
from storage import SavedAction, SavedGame, SavedSeat, Storage

KEEPALIVE_SECONDS = 15
# Before each move of an automated player, so that people can follow the game
BOT_PAUSE_SECONDS = float(os.environ.get("HALMA_BOT_PAUSE", "0.6"))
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


class NewPlayer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=40)
    automated: bool = Field(False, description="The server plays this seat")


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
        description="Secret for this seat. Shown once. null for an automated player"
    )
    game: GameOut


class Problem(BaseModel):
    code: str
    detail: str


# Games in use


@dataclass
class Room:
    id: str
    halma: Halma
    names: list[str] = field(default_factory=list)
    token_hashes: list[str | None] = field(default_factory=list)  # None for an automated player
    bots: dict[int, AutomatedPlayer] = field(default_factory=dict)
    bot_task: asyncio.Task | None = None
    actions: int = 0  # saved moves and resignations
    version: int = 1
    changed: asyncio.Condition = field(default_factory=asyncio.Condition)

    @property
    def status(self) -> str:
        if self.halma.result:
            return "finished"
        return "playing" if len(self.names) == len(self.halma.seats) else "waiting"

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


def restore(saved: SavedGame) -> Room:
    """Play a saved game again, up to where it was."""
    halma = Halma(saved.size, saved.players, saved.teams, saved.home_deadline, saved.first)
    for action in saved.actions:
        if action.start is None:
            halma.resign(action.seat)
        else:
            halma.move(parse(action.start), parse(action.end))
    return Room(
        id=saved.id,
        halma=halma,
        names=[seat.name for seat in saved.seats],
        token_hashes=[seat.token_hash for seat in saved.seats],
        bots={seat.seat: AutomatedPlayer(seat.seat) for seat in saved.seats if seat.automated},
        actions=len(saved.actions),
    )


# Changes are saved before they are made, so that a failure to save leaves the game as it was


def play(room: Room, start: str, end: str) -> None:
    """Make a move for the seat whose turn it is."""
    squares = parse(start), parse(end)
    room.halma.find_path(*squares)  # refuses an illegal move
    save_action(room, room.halma.to_move, start, end)
    room.halma.move(*squares)


def leave(room: Room, seat: int) -> None:
    save_action(room, seat)
    room.halma.resign(seat)


def save_action(room: Room, seat: int, start: str | None = None, end: str | None = None) -> None:
    number = room.actions + 1
    app.state.storage.add(
        SavedAction(game_id=room.id, number=number, seat=seat, start=start, end=end)
    )
    room.actions = number


class ApiError(Exception):
    def __init__(self, status: int, code: str, detail: str):
        self.status, self.code, self.detail = status, code, detail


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
                name=room.names[seat - 1] if seat <= len(room.names) else None,
                automated=seat in room.bots,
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
        await asyncio.sleep(BOT_PAUSE_SECONDS)
        if not room.bot_to_move:  # someone resigned in the meantime
            return
        halma = room.halma
        moves = [path_out(path) for path in halma.legal_paths(halma.to_move)]
        choice = room.bots[halma.to_move].choose(game_out(room).model_dump(by_alias=True), moves)
        play(room, choice["from"], choice["to"])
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


def find_seat(
    room: Annotated[Room, Depends(find_room)],
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))],
) -> int:
    given = hash_token(credentials.credentials) if credentials else ""
    for seat, token_hash in enumerate(room.token_hashes, start=1):
        if token_hash and secrets.compare_digest(token_hash, given):
            return seat
    raise ApiError(401, "invalid_token", "Send the token you got when joining this game")


def hash_token(token: str) -> str:
    """Only this is stored, so the database does not give access to anyone's seat."""
    return sha256(token.encode()).hexdigest()


def require_playing(room: Room) -> None:
    if room.status == "waiting":
        raise ApiError(409, "game_not_started", "Waiting for players to join")
    if room.status == "finished":
        raise ApiError(409, "game_over", "This game is finished")


RoomDep = Annotated[Room, Depends(find_room)]
SeatDep = Annotated[int, Depends(find_seat)]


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
    try:
        halma = Halma(**body.model_dump())
    except ValueError as error:
        raise ApiError(422, "invalid_settings", str(error))
    room = Room(id=secrets.token_urlsafe(8), halma=halma)
    app.state.storage.add(SavedGame(id=room.id, first=halma.to_move, **body.model_dump()))
    rooms[room.id] = room
    return game_out(room)


@router.post("/games/{game_id}/players", status_code=201)
async def join_game(room: RoomDep, body: NewPlayer) -> Joined:
    """Take the next open seat. The game starts when the last seat fills."""
    if room.status != "waiting":
        raise ApiError(409, "game_full", "Every seat is taken")
    seat = len(room.names) + 1
    if body.automated:
        if len(room.bots) == len(room.halma.seats) - 1:
            raise ApiError(409, "person_needed", "At least one seat has to be for a person")
    token = None if body.automated else secrets.token_urlsafe(24)
    token_hash = hash_token(token) if token else None
    app.state.storage.add(
        SavedSeat(
            game_id=room.id,
            seat=seat,
            name=body.name,
            automated=body.automated,
            token_hash=token_hash,
        )
    )
    if body.automated:
        room.bots[seat] = AutomatedPlayer(seat)
    room.names.append(body.name)
    room.token_hashes.append(token_hash)
    joined = Joined(seat=seat, token=token, game=game_out(room))
    await announce(room)
    return joined


@router.get("/games/{game_id}")
async def get_game(room: RoomDep) -> GameOut:
    """The whole position. Enough to draw the board."""
    return game_out(room)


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


app.include_router(router)
if WEB_PAGES.is_dir():  # built with npm run build in halma_web
    app.frontend("/", directory=WEB_PAGES)
