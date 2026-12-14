"""Seeded RNG plumbing — one object, handed down, logged with every run.

WHY THIS EXISTS
    Experiments are worthless without reproducibility. Every stochastic choice
    (bot jitter, spawn offsets, exploration rolls) pulls from an ``Rng`` derived from
    the run seed. Streams are derived per subsystem, so adding a new random consumer
    never reshuffles an existing experiment.

    ``Rng(7, "bots").fork("rusher")`` is an independent stream, determined by the
    (seed, stream-path) pair rather than by the parent's call order.
"""

from __future__ import annotations

import hashlib
import random
from collections.abc import Sequence
from typing import TypeVar

T = TypeVar("T")


def _derive(seed: int, stream: str) -> int:
    """Stable 64-bit seed from (seed, stream path). Never use hash(): it is salted."""
    digest = hashlib.blake2b(f"{seed}:{stream}".encode(), digest_size=8).digest()
    return int.from_bytes(digest, "big")


class Rng:
    """Deterministic, forkable random source wrapping ``random.Random``."""

    def __init__(self, seed: int = 0, stream: str = "root") -> None:
        self.seed = int(seed)
        self.stream = stream
        self._r = random.Random(_derive(self.seed, stream))

    def fork(self, name: str) -> Rng:
        """Independent stream, deterministic given the parent's (seed, stream)."""
        child = f"{self.stream}/{name}"
        return Rng(self.seed, child)

    # --- draws --------------------------------------------------------------
    def random(self) -> float:
        return self._r.random()

    def uniform(self, lo: float, hi: float) -> float:
        return self._r.uniform(lo, hi)

    def randint(self, lo: int, hi: int) -> int:
        return self._r.randint(lo, hi)

    def gauss(self, mu: float = 0.0, sigma: float = 1.0) -> float:
        return self._r.gauss(mu, sigma)

    def chance(self, p: float) -> bool:
        """True with probability ``p`` (clamped to 0..1)."""
        return self._r.random() < max(0.0, min(1.0, p))

    def choice(self, seq: Sequence[T]) -> T:
        return self._r.choice(seq)

    def shuffle(self, seq: list) -> None:
        self._r.shuffle(seq)

    def weighted(self, options: Sequence[T], weights: Sequence[float]) -> T:
        """Pick one option with the given relative weights."""
        total = sum(weights)
        if total <= 0:
            return self._r.choice(options)
        roll = self._r.random() * total
        acc = 0.0
        for option, weight in zip(options, weights, strict=False):
            acc += weight
            if roll <= acc:
                return option
        return options[-1]

    # --- state (used by the replay harness) ---------------------------------
    def get_state(self):
        return self._r.getstate()

    def set_state(self, state) -> None:
        self._r.setstate(state)

    def __repr__(self) -> str:
        return f"Rng(seed={self.seed}, stream={self.stream!r})"
