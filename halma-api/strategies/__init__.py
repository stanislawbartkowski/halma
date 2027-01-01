"""How automated players choose their moves. Every strategy is a file in this folder.

To add one, put a file here with a class like this. The server finds it when it starts, and the
browser offers it with its levels:

    from halma import Halma
    from strategies import Path, Strategy

    class Hasty(Strategy):
        id = "hasty"
        title = "Hasty"
        description = "Takes the longest move it can find."
        levels = {"easy": 2, "medium": 3, "hard": 100}

        def choose(self, game: Halma) -> Path:
            paths = game.legal_paths(game.to_move)
            return max(paths, key=lambda path: min(len(path), self.settings))

To see how good it is: uv run compare.py hasty:hard race:medium
"""

import random
from importlib import import_module
from pkgutil import iter_modules
from typing import Any, ClassVar

from halma import Halma, Square

Path = list[Square]  # start, every landing square, end


class Strategy:
    id: ClassVar[str]  # saved with every game, so do not change it later
    title: ClassVar[str]
    description: ClassVar[str]
    levels: ClassVar[dict[str, Any]]  # from weak to strong, with what the strategy needs for each
    default_level: ClassVar[str] = "medium"

    def __init__(self, level: str | None = None, rng: random.Random | None = None):
        self.level = level or self.default_level
        self.settings = self.levels[self.level]
        self.rng = rng or random.Random()  # pass a seeded one for repeatable games

    def __init_subclass__(cls) -> None:
        STRATEGIES[cls.id] = cls

    def choose(self, game: Halma) -> Path:
        """One of the legal paths of the seat whose turn it is.

        The game is a copy, so you can try moves on it. See tools.py for what can help with that.
        """
        raise NotImplementedError


STRATEGIES: dict[str, type[Strategy]] = {}
DEFAULT = "race"


def create(
    strategy: str | None = None, level: str | None = None, rng: random.Random | None = None
) -> Strategy:
    """A player with this strategy and level. Raises a ValueError if there is no such thing."""
    found = STRATEGIES.get(strategy or DEFAULT)
    if found is None:
        raise ValueError(f"No strategy {strategy}. There are: {', '.join(STRATEGIES)}")
    if level is not None and level not in found.levels:
        raise ValueError(f"{found.title} has no level {level}. There are: {', '.join(found.levels)}")
    return found(level, rng)


for module in iter_modules(__path__):
    import_module(f"{__name__}.{module.name}")
