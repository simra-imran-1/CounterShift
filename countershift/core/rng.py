"""Seeded RNG plumbing — one object, handed down, logged with every run.

WHY THIS EXISTS
    Experiments are worthless without reproducibility. Every stochastic choice
    (bot jitter, telegraph timing, epsilon-greedy exploration, spawn offsets) pulls
    from a ``Rng`` derived from the run seed. Streams are derived per subsystem so
    adding a new random consumer never reshuffles an existing experiment.

    ``Rng.fork("policy")`` -> independent stream, deterministic given the parent seed.

STATUS: STUB — interface agreed, bodies pending.
"""

from __future__ import annotations

from typing import Sequence, TypeVar

T = TypeVar("T")


class Rng:
    """Deterministic, forkable random source wrapping ``random.Random``.

    TODO(build):
        * store ``seed:int`` and ``stream:str``; instantiate ``random.Random(h)`` where
          h = blake2b(f"{seed}:{stream}").digest() truncated to int.
        * expose ``uniform, randint, choice, random, gauss, shuffle`` thin wrappers.
        * ``fork(name)`` returns Rng(seed, f"{self.stream}/{name}").
    """

    def __init__(self, seed: int = 0, stream: str = "root") -> None:
        self.seed = seed
        self.stream = stream

    def fork(self, name: str) -> "Rng":
        raise NotImplementedError("Rng.fork")

    def uniform(self, lo: float, hi: float) -> float:
        raise NotImplementedError

    def randint(self, lo: int, hi: int) -> int:
        raise NotImplementedError

    def random(self) -> float:
        raise NotImplementedError

    def choice(self, seq: Sequence[T]) -> T:
        raise NotImplementedError

    def gauss(self, mu: float, sigma: float) -> float:
        raise NotImplementedError
