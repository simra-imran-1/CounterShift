"""Scripted player bots: the repeatable test subjects. Ground truth for everything.

WHY THIS EXISTS
    Every claim in the report rests on these bots. They are therefore *specifications*,
    not helpers: each bot is a stated behavioural definition, seeded, and unit-tested
    for the property it claims (e.g. "the rusher spends >70% of time within 120 px").

    They also invalidate themselves if they are too simple: a bot that reacts on the
    exact frame the boss telegraphs teaches the classifier a timing a human cannot
    produce. Hence ``reaction_delay`` and ``aim_noise`` are part of every bot.

THE ZOO
    Rusher      -> AGG ground truth. Beelines, attacks on cooldown, dodges reactively
                   (and often too late). Tests: does SHIELD punish this?
    Kiter       -> H&R ground truth. Stays at range, darts in for one hit, retreats.
                   Tests: does SLAM/RANGED catch the retreat path?
    Camper      -> DEF ground truth. Holds a corner/max range, attacks only when the
                   boss is inside its comfort zone, dodges diligently.
                   Tests: does RANGED out-range it?
    RandomMover -> noise/control. Random walk + random actions. Tests: does the
                   classifier admit "UNKNOWN" instead of hallucinating a style?

    Plus two "human-like" bots for the report's honesty section:
    Blended     -> mixes two archetypes with weight alpha (see dataset.py)
    NoisyHuman  -> optimal-ish play with reaction delay 150-300 ms and aim error

CONTRACT
    Bots implement ``InputSource`` -> ``Intent``. They may read the WorldSnapshot but
    NOT any AI internals (no peeking at the style label, no reading the policy). That
    isolation is what makes the evaluation meaningful.

STATUS: STUB — behaviours specified, bodies pending.
"""

from __future__ import annotations

from countershift.core.rng import Rng
from countershift.core.types import WorldSnapshot
from countershift.entities.intent import Intent


class BotController:
    """Base class: shared reaction-delay pipeline, aim noise, and Intent assembly."""

    name: str = "bot"
    archetype: str = "balanced"     # ground-truth label used for the corpus

    def __init__(self, rng: Rng, *, reaction_delay: float = 0.22,
                 aim_noise: float = 0.08) -> None:
        self.rng = rng
        self.reaction_delay = reaction_delay
        self.aim_noise = aim_noise

    def reset(self, world: WorldSnapshot) -> None:
        return None

    def poll(self, dt: float, world: WorldSnapshot) -> Intent:
        """Delayed-reaction wrapper: buffer the world, decide on a stale snapshot."""
        return self._policy(world)

    def _policy(self, world: WorldSnapshot) -> Intent:
        """Subclass hook: the actual behaviour, given the (delayed) world view."""
        return Intent()


class RusherBot(BotController):
    name, archetype = "rusher", "berserker"

    def _policy(self, world: WorldSnapshot) -> Intent:
        dx = world.boss.pos[0] - world.player.pos[0]
        dy = world.boss.pos[1] - world.player.pos[1]
        return Intent(move=(dx, dy), aim=(dx, dy), attack_pressed=True,
                      dodge_pressed=world.boss.telegraph_active and self.rng.chance(0.25))

    # TODO(build): move directly at the boss; attack when in range and cooldown ready;
    # dodge only when a telegraph is already active (i.e. always half a beat late).


class KiterBot(BotController):
    name, archetype = "kiter", "opportunist"

    def _policy(self, world: WorldSnapshot) -> Intent:
        dx = world.boss.pos[0] - world.player.pos[0]
        dy = world.boss.pos[1] - world.player.pos[1]
        return Intent(move=(-dx, -dy), aim=(dx, dy), attack_pressed=self.rng.chance(0.2),
                      dodge_pressed=world.boss.telegraph_active and self.rng.chance(0.7))

    # TODO(build): maintain a target radius (configurable); attack only during a boss
    # recovery/vulnerable window, then immediately retreat along a tangent.
    # Add a small random "greed" chance to stay one beat too long — that is what makes
    # it beatable and human.


class CamperBot(BotController):
    name, archetype = "camper", "turtle"

    def _policy(self, world: WorldSnapshot) -> Intent:
        dx = world.boss.pos[0] - world.player.pos[0]
        dy = world.boss.pos[1] - world.player.pos[1]
        return Intent(move=(0.0, 0.0), aim=(dx, dy), attack_pressed=self.rng.chance(0.2),
                      dodge_pressed=world.boss.telegraph_active and self.rng.chance(0.9))

    # TODO(build): run to an anchor point away from the boss, hold it, attack only when
    # the boss enters comfort range, dodge with discipline (always on telegraph).


class RandomMoverBot(BotController):
    name, archetype = "random", "random"

    def _policy(self, world: WorldSnapshot) -> Intent:
        return Intent(move=(self.rng.uniform(-1.0, 1.0), self.rng.uniform(-1.0, 1.0)),
                      aim=(1.0, 0.0), attack_pressed=self.rng.chance(0.15),
                      dodge_pressed=self.rng.chance(0.1))

    # TODO(build): random direction re-sampled every 0.5-1.5 s, random attacks.
    # Used as the noise baseline for classifier calibration.


class BlendedBot(BotController):
    """Two archetypes mixed with weight alpha. Prevents cartoonish label clusters."""

    name, archetype = "blended", "balanced"

    def _policy(self, world: WorldSnapshot) -> Intent:
        return self.a.poll(0.0, world) if self.rng.chance(self.alpha) else self.b.poll(0.0, world)

    def __init__(self, rng: Rng, a: BotController, b: BotController, alpha: float) -> None:
        super().__init__(rng)
        self.a, self.b, self.alpha = a, b, alpha

    # TODO(build): at each decision, pick a's or b's Intent with prob alpha.


class NoisyHumanBot(BotController):
    """Best-effort human simulation: longer delay, aim error, imperfect dodges."""

    name, archetype = "noisy_human", "balanced"

    def _policy(self, world: WorldSnapshot) -> Intent:
        return KiterBot(self.rng)._policy(world)


class BotFactory:
    """Builds a bot by name, seeded. Names are stable strings used in logs/CSVs."""

    @staticmethod
    def build(kind: str, rng: Rng, cfg=None) -> BotController:  # noqa: ANN001
        if kind == "rusher":
            return RusherBot(rng)
        if kind == "kiter":
            return KiterBot(rng)
        if kind == "camper":
            return CamperBot(rng)
        if kind == "random":
            return RandomMoverBot(rng)
        if kind == "noisy_human":
            return NoisyHumanBot(rng, reaction_delay=0.26, aim_noise=0.14)
        if kind == "blended":
            return BlendedBot(rng, RusherBot(rng), KiterBot(rng), 0.5)
        raise ValueError(f"unknown bot {kind!r}")
