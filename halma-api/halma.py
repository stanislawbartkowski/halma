"""Halma rules. Pure Python: no web framework, no I/O.

Squares are (column, row) tuples counted from the bottom-left corner, written
"a1" to "p16" at the edges of the module. Seats are numbered clockwise from 1.
"""

import copy
import random
from collections import deque
from dataclasses import dataclass

Square = tuple[int, int]

# Row lengths of a camp, counted from the board edge: (board size, players) -> rows
CAMPS = {
    (8, 2): (4, 3, 2, 1),  # 10 pieces
    (10, 2): (5, 4, 3, 2, 1),  # 15 pieces
    (16, 2): (5, 5, 4, 3, 2),  # 19 pieces
    (16, 4): (4, 4, 3, 2),  # 13 pieces
}
DIRECTIONS = [(dc, dr) for dc in (-1, 0, 1) for dr in (-1, 0, 1) if dc or dr]


class IllegalMove(Exception):
    pass


@dataclass(frozen=True)
class Move:
    turn: int
    seat: int
    path: list[Square]  # start, every landing square, end


@dataclass(frozen=True)
class Result:
    winners: list[int]
    reason: str  # camp_filled | resignation | home_deadline | no_moves


def parse(name: str) -> Square:
    return ord(name[0]) - ord("a"), int(name[1:]) - 1


def label(square: Square) -> str:
    return f"{chr(ord('a') + square[0])}{square[1] + 1}"


class Halma:
    def __init__(self, size=16, players=2, teams=False, home_deadline=None, first=None):
        if (size, players) not in CAMPS:
            raise ValueError(f"No {players}-player game on a {size}x{size} board")
        if teams and players != 4:
            raise ValueError("Team play needs 4 players")

        self.size = size
        self.teams = teams
        self.home_deadline = home_deadline
        self.seats = list(range(1, players + 1))

        base = {(c, r) for r, width in enumerate(CAMPS[size, players]) for c in range(width)}
        far = size - 1
        corners = [
            base,  # bottom left
            {(c, far - r) for c, r in base},  # top left
            {(far - c, far - r) for c, r in base},  # top right
            {(far - c, r) for c, r in base},  # bottom right
        ]
        if players == 2:
            corners = [corners[0], corners[2]]
        self.home = dict(zip(self.seats, corners))
        self.target = {seat: self.home[self.opposite(seat)] for seat in self.seats}
        self.pieces = {seat: set(camp) for seat, camp in self.home.items()}

        self.active = set(self.seats)
        self.to_move = first or random.choice(self.seats)
        self.turn = 1
        self.history: list[Move] = []
        self.result: Result | None = None

    def copy(self) -> "Halma":
        """A second game in the same position, which can go on without changing this one."""
        other = copy.copy(self)
        other.pieces = {seat: set(squares) for seat, squares in self.pieces.items()}
        other.active = set(self.active)
        other.history = list(self.history)
        return other

    def opposite(self, seat: int) -> int:
        half = len(self.seats) // 2
        return (seat - 1 + half) % len(self.seats) + 1

    def side(self, seat: int) -> list[int]:
        """The seats that win together with this one."""
        return sorted([seat, self.opposite(seat)]) if self.teams else [seat]

    # Moves

    def paths_from(self, seat: int, origin: Square) -> dict[Square, list[Square]]:
        """Every square this piece can reach this turn, with a shortest route to it."""
        if origin not in self.pieces[seat]:
            return {}
        occupied = set().union(*self.pieces.values()) - {origin}
        target = self.target[seat]

        def can_land(here: Square, there: Square) -> bool:
            on_board = 0 <= there[0] < self.size and 0 <= there[1] < self.size
            leaves_target = here in target and there not in target
            return on_board and there not in occupied and not leaves_target

        jumps = {origin: [origin]}
        queue = deque([origin])
        while queue:
            here = queue.popleft()
            for dc, dr in DIRECTIONS:
                over = here[0] + dc, here[1] + dr
                there = here[0] + 2 * dc, here[1] + 2 * dr
                if over in occupied and there not in jumps and can_land(here, there):
                    jumps[there] = jumps[here] + [there]
                    queue.append(there)
        del jumps[origin]  # ending where you started is not a move

        steps = {}
        for dc, dr in DIRECTIONS:
            there = origin[0] + dc, origin[1] + dr
            if can_land(origin, there):
                steps[there] = [origin, there]
        return jumps | steps

    def legal_paths(self, seat: int) -> list[list[Square]]:
        return [
            path
            for origin in sorted(self.pieces[seat])
            for _, path in sorted(self.paths_from(seat, origin).items())
        ]

    def find_path(self, origin: Square, destination: Square) -> list[Square]:
        """The route of a move for the seat whose turn it is, if the move is legal."""
        if self.result:
            raise IllegalMove("The game is over")
        seat = self.to_move
        if origin not in self.pieces[seat]:
            raise IllegalMove(f"Seat {seat} has no piece on {label(origin)}")
        path = self.paths_from(seat, origin).get(destination)
        if path is None:
            raise IllegalMove(f"{label(origin)} cannot reach {label(destination)}")
        return path

    def move(self, origin: Square, destination: Square) -> Move:
        """Play a move for the seat whose turn it is."""
        path = self.find_path(origin, destination)
        seat = self.to_move
        self.pieces[seat].remove(origin)
        self.pieces[seat].add(destination)
        played = Move(self.turn, seat, path)
        self.history.append(played)
        self.turn += 1

        if all(self.pieces[s] == self.target[s] for s in self.side(seat)):
            self.result = Result(self.side(seat), "camp_filled")
        elif self._missed_home_deadline(seat):
            self._eliminate(seat, "home_deadline")
        if not self.result:
            self._pass_turn()
        return played

    def resign(self, seat: int) -> None:
        self._eliminate(seat, "resignation")
        if not self.result and self.to_move == seat:
            self._pass_turn()

    # Turn order and endings

    def _missed_home_deadline(self, seat: int) -> bool:
        if self.home_deadline is None:
            return False
        moves_made = sum(move.seat == seat for move in self.history)
        return moves_made >= self.home_deadline and bool(self.pieces[seat] & self.home[seat])

    def _eliminate(self, seat: int, reason: str) -> None:
        """Take a seat (in team play, its whole team) out of the game.

        Its pieces leave the board, because pieces nobody can move would block
        the opposite player's target camp for good.
        """
        for lost in self.side(seat):
            self.active.discard(lost)
        remaining = sorted(self.active)
        if remaining == self.side(remaining[0]):
            self.result = Result(remaining, reason)
        else:
            self.pieces[seat].clear()

    def _pass_turn(self) -> None:
        """Hand over clockwise, skipping seats that are out or cannot move."""
        start = self.seats.index(self.to_move) + 1
        for seat in self.seats[start:] + self.seats[:start]:
            if seat in self.active and self.legal_paths(seat):
                self.to_move = seat
                return
        self.result = Result([], "no_moves")
