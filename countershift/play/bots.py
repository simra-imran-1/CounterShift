"""Seeded, delayed-reaction controllers used as repeatable player subjects."""

from __future__ import annotations

import math

from countershift.core.rng import Rng
from countershift.entities.intent import Intent


def _unit(x: float, y: float) -> tuple[float, float]:
    norm = (x * x + y * y) ** 0.5
    return (x / norm, y / norm) if norm else (0.0, 0.0)


def _to_boss(world) -> tuple[float, float]:
    return _unit(world.boss.pos[0] - world.player.pos[0], world.boss.pos[1] - world.player.pos[1])


def _distance(world) -> float:
    dx = world.player.pos[0] - world.boss.pos[0]
    dy = world.player.pos[1] - world.boss.pos[1]
    return (dx * dx + dy * dy) ** 0.5


def _punish_window(world) -> bool:
    """Return whether committing is fair because the boss is vulnerable/recovering."""
    return bool(
        world.boss.is_vulnerable
        or (not world.boss.telegraph_active and world.boss.mode_elapsed < 0.75)
    )


class BotController:
    name, archetype = "bot", "balanced"

    def __init__(self, rng: Rng, *, reaction_delay: float = 0.22, aim_noise: float = 0.08) -> None:
        self.rng = rng
        self.reaction_delay = reaction_delay
        self.aim_noise = aim_noise
        self._view = None
        self._wait = 0.0

    def reset(self, world) -> None:
        self._view, self._wait = world, self.reaction_delay

    def poll(self, dt: float, world) -> Intent:
        if self._view is None:
            self.reset(world)
        self._wait -= dt
        self._current_dt = dt
        if self._wait <= 0:
            self._view, self._wait = world, self.reaction_delay
        return self._policy(self._view)

    def _policy(self, world) -> Intent:
        return Intent()

    def _aim_at_boss(self, world) -> tuple[float, float]:
        """Aim at the boss with seeded angular noise for human-like misses."""
        dx = world.boss.pos[0] - world.player.pos[0]
        dy = world.boss.pos[1] - world.player.pos[1]
        angle = math.atan2(dy, dx) + self.rng.gauss(0.0, self.aim_noise)
        return math.cos(angle), math.sin(angle)

    def describe(self) -> dict:
        return {
            "name": self.name,
            "archetype": self.archetype,
            "reaction_delay": self.reaction_delay,
            "aim_noise": self.aim_noise,
        }


class RusherBot(BotController):
    name, archetype = "rusher", "berserker"

    def __init__(self, rng, *, aggression=0.95, dodge_discipline=0.25, **kwargs):
        super().__init__(rng, **kwargs)
        self.aggression, self.dodge_discipline = aggression, dodge_discipline

    def _policy(self, world) -> Intent:
        direction = _to_boss(world)
        return Intent(
            direction,
            self._aim_at_boss(world),
            (_distance(world) < 115 or (_punish_window(world) and _distance(world) < 180))
            and self.rng.chance(self.aggression),
            world.boss.telegraph_active and self.rng.chance(self.dodge_discipline),
        )


class KiterBot(BotController):
    name, archetype = "kiter", "opportunist"

    def __init__(self, rng, *, target_radius=240.0, greed=0.20, dodge_discipline=0.70, **kwargs):
        super().__init__(rng, **kwargs)
        self.target_radius, self.greed, self.dodge_discipline = (
            target_radius,
            greed,
            dodge_discipline,
        )

    def reset(self, world) -> None:
        super().reset(world)
        self.state, self.timer, self._side, self.greedy = "kite", 0.0, 1.0, 0.2

    def _policy(self, world) -> Intent:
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
            # A readable hit-and-run signature: retreat on the boss-player axis.
            move = (-direction[0], -direction[1])
        elif self.target_radius - 80 < distance < self.target_radius + 60:
            move = (-direction[1] * self._side, direction[0] * self._side)
        else:
            move = (-direction[0], -direction[1]) if distance < 160 else direction
        attack = self.state == "strike" or (
            self.state == "commit" and self.rng.chance(0.1 + self.greed * 0.1)
        )
        dodge = world.boss.telegraph_active and self.rng.chance(self.dodge_discipline)
        return Intent(_unit(*move), self._aim_at_boss(world), attack, dodge)


class CamperBot(BotController):
    name, archetype = "camper", "turtle"

    def __init__(
        self, rng, *, anchor_range=420.0, comfort_zone=200.0, dodge_discipline=0.90, **kwargs
    ):
        super().__init__(rng, **kwargs)
        self.anchor_range, self.comfort_zone, self.dodge_discipline = (
            anchor_range,
            comfort_zone,
            dodge_discipline,
        )

    def _policy(self, world) -> Intent:
        direction = _to_boss(world)
        distance = _distance(world)
        move = (
            (-direction[0], -direction[1])
            if distance < self.comfort_zone
            else (direction if distance > self.anchor_range else (0.0, 0.0))
        )
        return Intent(
            move,
            self._aim_at_boss(world),
            (distance < 115 or (_punish_window(world) and distance < 180))
            and self.rng.chance(0.35),
            world.boss.telegraph_active and self.rng.chance(self.dodge_discipline),
        )


class RandomMoverBot(BotController):
    name, archetype = "random", "random"

    def __init__(self, rng, *, resample_interval=(0.5, 1.5), attack_prob=0.15, **kwargs):
        super().__init__(rng, **kwargs)
        self.resample_interval, self.attack_prob = tuple(resample_interval), attack_prob

    def reset(self, world) -> None:
        super().reset(world)
        self._move, self._epoch = (0.0, 0.0), 0.0

    def _policy(self, world) -> Intent:
        self._epoch -= 1 / 60
        if self._epoch <= 0:
            self._epoch = self.rng.uniform(*self.resample_interval)
            self._move = (
                _unit(self.rng.uniform(-1, 1), self.rng.uniform(-1, 1))
                if self.rng.chance(0.85)
                else (0.0, 0.0)
            )
        return Intent(
            self._move,
            self._aim_at_boss(world),
            self.rng.chance(self.attack_prob) and (_distance(world) < 150 or _punish_window(world)),
            self.rng.chance(0.03) and world.boss.telegraph_active,
        )


class BlendedBot(BotController):
    name, archetype = "blended", "balanced"

    def __init__(self, rng: Rng, a: BotController, b: BotController, alpha: float) -> None:
        super().__init__(rng)
        self.a, self.b, self.alpha = a, b, alpha
        self.choice, self._epoch = a, 0.0

    def reset(self, world) -> None:
        super().reset(world)
        self.a.reset(world)
        self.b.reset(world)
        self._epoch = 0.0

    def _policy(self, world) -> Intent:
        self._epoch -= 1 / 60
        dt = getattr(self, "_current_dt", 1 / 60)
        a, b = self.a.poll(dt, world), self.b.poll(dt, world)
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

    def __init__(self, rng: Rng, *, reaction_delay: float = 0.26, aim_noise: float = 0.14) -> None:
        super().__init__(rng, reaction_delay=reaction_delay, aim_noise=aim_noise)


class ShifterBot(BotController):
    """Seeded rusher-to-camper switch used to measure adaptation latency."""

    name, archetype = "shifter", "shifter"

    def __init__(self, rng: Rng, *, switch_at: float | None = None, **kwargs) -> None:
        super().__init__(rng, **kwargs)
        self.switch_at = switch_at
        self._rusher = RusherBot(rng.fork("rusher"), **kwargs)
        self._camper = CamperBot(rng.fork("camper"), **kwargs)

    def reset(self, world) -> None:
        super().reset(world)
        self._switch_at = self.switch_at or self.rng.uniform(20.0, 35.0)
        self._rusher.reset(world)
        self._camper.reset(world)

    def _policy(self, world) -> Intent:
        dt = getattr(self, "_current_dt", 1 / 60)
        if world.t < self._switch_at:
            return self._rusher.poll(dt, world)
        return self._camper.poll(dt, world)


class BotFactory:
    @staticmethod
    def build(kind: str, rng: Rng, cfg=None, tier: str = "regular") -> BotController:
        reaction_delay = float(cfg.get("bots.reaction_delay", 0.22)) if cfg else 0.22
        aim_noise = float(cfg.get("bots.aim_noise", 0.08)) if cfg else 0.08
        tier_cfg = (cfg.get(f"bots.tiers.{tier}", {}) if cfg else {}) or {}
        reaction_delay *= float(tier_cfg.get("reaction_delay", 1.0))
        aim_noise *= float(tier_cfg.get("aim_noise", 1.0))
        discipline_mult = float(tier_cfg.get("dodge_discipline", 1.0))

        def discipline(path, default):
            return min(1.0, float(cfg.get(path, default)) * discipline_mult) if cfg else default

        if kind == "rusher":
            return RusherBot(
                rng.fork("rusher"),
                reaction_delay=reaction_delay,
                aim_noise=aim_noise,
                aggression=float(cfg.get("bots.rusher.aggression", 0.95)) if cfg else 0.95,
                dodge_discipline=discipline("bots.rusher.dodge_discipline", 0.25),
            )
        if kind == "kiter":
            return KiterBot(
                rng.fork("kiter"),
                reaction_delay=reaction_delay,
                aim_noise=aim_noise,
                target_radius=float(cfg.get("bots.kiter.target_radius", 240)) if cfg else 240,
                greed=float(cfg.get("bots.kiter.greed", 0.2)) if cfg else 0.2,
                dodge_discipline=discipline("bots.kiter.dodge_discipline", 0.7),
            )
        if kind == "camper":
            return CamperBot(
                rng.fork("camper"),
                reaction_delay=reaction_delay,
                aim_noise=aim_noise,
                anchor_range=float(cfg.get("bots.camper.anchor_range", 420)) if cfg else 420,
                comfort_zone=float(cfg.get("bots.camper.comfort_zone", 200)) if cfg else 200,
                dodge_discipline=discipline("bots.camper.dodge_discipline", 0.9),
            )
        if kind in ("random", "random_mover"):
            return RandomMoverBot(
                rng.fork("random"),
                reaction_delay=reaction_delay,
                aim_noise=aim_noise,
                resample_interval=cfg.get("bots.random.resample_interval", [0.5, 1.5])
                if cfg
                else [0.5, 1.5],
                attack_prob=float(cfg.get("bots.random.attack_prob", 0.15)) if cfg else 0.15,
            )
        if kind == "noisy_human":
            return NoisyHumanBot(
                rng.fork("human"),
                reaction_delay=float(cfg.get("bots.noisy_human.reaction_delay", 0.26))
                if cfg
                else 0.26,
                aim_noise=float(cfg.get("bots.noisy_human.aim_noise", 0.14)) if cfg else 0.14,
            )
        if kind == "shifter":
            return ShifterBot(
                rng.fork("shifter"), reaction_delay=reaction_delay, aim_noise=aim_noise
            )
        if kind == "blended":
            return BlendedBot(
                rng,
                RusherBot(
                    rng.fork("a"),
                    reaction_delay=reaction_delay,
                    aim_noise=aim_noise,
                    aggression=float(cfg.get("bots.rusher.aggression", 0.95)) if cfg else 0.95,
                    dodge_discipline=float(cfg.get("bots.rusher.dodge_discipline", 0.25))
                    if cfg
                    else 0.25,
                ),
                KiterBot(
                    rng.fork("b"),
                    reaction_delay=reaction_delay,
                    aim_noise=aim_noise,
                    target_radius=float(cfg.get("bots.kiter.target_radius", 240)) if cfg else 240,
                    greed=float(cfg.get("bots.kiter.greed", 0.2)) if cfg else 0.2,
                    dodge_discipline=float(cfg.get("bots.kiter.dodge_discipline", 0.7))
                    if cfg
                    else 0.7,
                ),
                float(
                    cfg.get("bots.blend_alpha", cfg.get("modeling.corpus.blend_max", 0.5))
                    if cfg
                    else 0.5
                ),
            )
        raise ValueError(f"unknown bot kind: {kind}")
