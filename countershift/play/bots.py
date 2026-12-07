"""Seeded, delayed-reaction controllers used as repeatable player subjects."""

from __future__ import annotations

import math

from countershift.core.rng import Rng
from countershift.entities.intent import Intent


def _unit(x: float, y: float) -> tuple[float, float]:
    norm = (x * x + y * y) ** 0.5
    return (x / norm, y / norm) if norm else (0.0, 0.0)


def _to_boss(world) -> tuple[float, float]:  # noqa: ANN001
    return _unit(world.boss.pos[0] - world.player.pos[0],
                 world.boss.pos[1] - world.player.pos[1])


def _distance(world) -> float:  # noqa: ANN001
    dx = world.player.pos[0] - world.boss.pos[0]
    dy = world.player.pos[1] - world.boss.pos[1]
    return (dx * dx + dy * dy) ** 0.5


class BotController:
    name, archetype = "bot", "balanced"

    def __init__(self, rng: Rng, *, reaction_delay: float = 0.22,
                 aim_noise: float = 0.08) -> None:
        self.rng = rng
        self.reaction_delay = reaction_delay
        self.aim_noise = aim_noise
        self._view = None
        self._wait = 0.0

    def reset(self, world) -> None:  # noqa: ANN001
        self._view, self._wait = world, self.reaction_delay

    def poll(self, dt: float, world) -> Intent:  # noqa: ANN001
        if self._view is None:
            self.reset(world)
        self._wait -= dt
        if self._wait <= 0:
            self._view, self._wait = world, self.reaction_delay
        return self._policy(self._view)

    def _policy(self, world) -> Intent:  # noqa: ANN001
        return Intent()

    def _aim_at_boss(self, world) -> tuple[float, float]:  # noqa: ANN001
        """Aim at the boss with seeded angular noise for human-like misses."""
        dx = world.boss.pos[0] - world.player.pos[0]
        dy = world.boss.pos[1] - world.player.pos[1]
        angle = math.atan2(dy, dx) + self.rng.gauss(0.0, self.aim_noise)
        return math.cos(angle), math.sin(angle)

    def describe(self) -> dict:
        return {"name": self.name, "archetype": self.archetype,
                "reaction_delay": self.reaction_delay, "aim_noise": self.aim_noise}


class RusherBot(BotController):
    name, archetype = "rusher", "berserker"

    def _policy(self, world) -> Intent:  # noqa: ANN001
        direction = _to_boss(world)
        return Intent(direction, self._aim_at_boss(world), _distance(world) < 115,
                      world.boss.telegraph_active and self.rng.chance(0.25))


class KiterBot(BotController):
    name, archetype = "kiter", "opportunist"

    def reset(self, world) -> None:  # noqa: ANN001
        super().reset(world)
        self.state, self.timer, self._side, self.greedy = "kite", 0.0, 1.0, 0.2

    def _policy(self, world) -> Intent:  # noqa: ANN001
        self.timer -= 1 / 60
        direction = _to_boss(world)
        distance = _distance(world)
        if self.state == "kite" and (world.boss.is_vulnerable or self.timer <= 0):
            self.state, self.timer = "commit", 0.35
        elif self.state == "commit" and distance < 115:
            self.state, self.timer = "strike", 0.15
        elif self.state == "strike":
            self.state, self.timer = "retreat", 0.85
        elif self.state == "retreat" and self.timer <= 0:
            self.state, self.timer = "kite", self.rng.uniform(1.0, 2.0)

        if self.state in ("commit", "strike"):
            move = direction
        elif self.state == "retreat":
            move = (-direction[0] - 0.35 * direction[1] * self._side,
                    -direction[1] + 0.35 * direction[0] * self._side)
        elif 160 < distance < 300:
            move = (-direction[1] * self._side, direction[0] * self._side)
        else:
            move = (-direction[0], -direction[1]) if distance < 160 else direction
        attack = self.state == "strike" or (self.state == "commit" and self.rng.chance(0.1))
        dodge = world.boss.telegraph_active and self.rng.chance(0.7)
        return Intent(_unit(*move), self._aim_at_boss(world), attack, dodge)


class CamperBot(BotController):
    name, archetype = "camper", "turtle"

    def _policy(self, world) -> Intent:  # noqa: ANN001
        direction = _to_boss(world)
        distance = _distance(world)
        move = (-direction[0], -direction[1]) if distance < 220 else (0.0, 0.0)
        return Intent(move, self._aim_at_boss(world), distance < 115 and self.rng.chance(0.35),
                      world.boss.telegraph_active and self.rng.chance(0.9))


class RandomMoverBot(BotController):
    name, archetype = "random", "random"

    def reset(self, world) -> None:  # noqa: ANN001
        super().reset(world)
        self._move, self._epoch = (0.0, 0.0), 0.0

    def _policy(self, world) -> Intent:  # noqa: ANN001
        self._epoch -= 1 / 60
        if self._epoch <= 0:
            self._epoch = self.rng.uniform(0.5, 1.5)
            self._move = (_unit(self.rng.uniform(-1, 1), self.rng.uniform(-1, 1))
                          if self.rng.chance(0.85) else (0.0, 0.0))
        return Intent(self._move, self._aim_at_boss(world), self.rng.chance(0.15),
                      self.rng.chance(0.03) and world.boss.telegraph_active)


class BlendedBot(BotController):
    name, archetype = "blended", "balanced"

    def __init__(self, rng: Rng, a: BotController, b: BotController, alpha: float) -> None:
        super().__init__(rng)
        self.a, self.b, self.alpha = a, b, alpha
        self.choice, self._epoch = a, 0.0

    def reset(self, world) -> None:  # noqa: ANN001
        super().reset(world)
        self.a.reset(world)
        self.b.reset(world)
        self._epoch = 0.0

    def _policy(self, world) -> Intent:  # noqa: ANN001
        self._epoch -= 1 / 60
        a, b = self.a.poll(0, world), self.b.poll(0, world)
        if self._epoch <= 0:
            self._epoch = self.rng.uniform(0.5, 1.5)
            self.choice = b if self.rng.chance(self.alpha) else a
        return self.choice

    def describe(self) -> dict:
        description = super().describe()
        description.update({"components": [self.a.name, self.b.name], "alpha": self.alpha})
        return description


class NoisyHumanBot(KiterBot):
    name, archetype = "noisy_human", "balanced"

    def __init__(self, rng: Rng, *, reaction_delay: float = 0.26,
                 aim_noise: float = 0.14) -> None:
        super().__init__(rng, reaction_delay=reaction_delay, aim_noise=aim_noise)


class BotFactory:
    @staticmethod
    def build(kind: str, rng: Rng, cfg=None) -> BotController:  # noqa: ANN001
        reaction_delay = float(cfg.get("bots.reaction_delay", 0.22)) if cfg else 0.22
        aim_noise = float(cfg.get("bots.aim_noise", 0.08)) if cfg else 0.08
        if kind == "rusher":
            return RusherBot(rng.fork("rusher"), reaction_delay=reaction_delay,
                             aim_noise=aim_noise)
        if kind == "kiter":
            return KiterBot(rng.fork("kiter"), reaction_delay=reaction_delay,
                            aim_noise=aim_noise)
        if kind == "camper":
            return CamperBot(rng.fork("camper"), reaction_delay=reaction_delay,
                             aim_noise=aim_noise)
        if kind in ("random", "random_mover"):
            return RandomMoverBot(rng.fork("random"), reaction_delay=reaction_delay,
                                  aim_noise=aim_noise)
        if kind == "noisy_human":
            return NoisyHumanBot(
                rng.fork("human"),
                reaction_delay=float(cfg.get("bots.noisy_human.reaction_delay", 0.26))
                if cfg else 0.26,
                aim_noise=float(cfg.get("bots.noisy_human.aim_noise", 0.14))
                if cfg else 0.14,
            )
        if kind == "blended":
            return BlendedBot(
                rng,
                RusherBot(rng.fork("a"), reaction_delay=reaction_delay,
                          aim_noise=aim_noise),
                KiterBot(rng.fork("b"), reaction_delay=reaction_delay,
                         aim_noise=aim_noise),
                float(cfg.get("bots.blend_alpha", 0.5)) if cfg else 0.5,
            )
        raise ValueError(f"unknown bot kind: {kind}")
