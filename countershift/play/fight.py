"""The fight orchestrator: ONE tick = the whole game, in a fixed, documented order.

WHY THIS EXISTS
    This is the spine of the project. It owns the per-tick pipeline that every other
    module plugs into, and it is identical for the playable build, headless eval, and
    replay. If the order here is right, every subsystem stays decoupled; if it is wrong,
    you get one-frame hit-detection bugs that take days to find.

THE TICK PIPELINE (order is normative — do not reorder without a test)
    1. advance clock            dt from the Clock (fixed or real)
    2. poll input               human keyboard / bot / replay -> Intent
    3. player.update(intent)    movement, cooldowns, attack state machine, dodge
    4. boss mode tick           the active mode acts (movement, telegraphs, attacks)
    5. projectiles.update       integrate + wall despawn
    6. hit resolution           player->boss, boss->player, projectiles->player
    7. outcome check            hp <= 0 / timeout -> Outcome, end fight
    8. snapshot world           build the immutable WorldSnapshot
    9. (telemetry hook)         M3 samples the window from the snapshot
   10. AI control tick          M6: features -> classify -> decide -> guard -> set_mode
   11. events flush             logger / HUD widgets / audio cues
   12. render                   *read-only* consumer, skipped when headless

    Steps 1-9 never read AI state. The AI only influences the world through
    ``boss.set_mode`` — one chokepoint, which is what makes static vs adaptive an
    honest A/B.

    ``update()`` and ``bus`` are optional injection points so the AI, telemetry and
    logging can attach later without touching this file.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field

from countershift.combat.boss_modes import BossModeRegistry, ModeContext, default_registry
from countershift.combat.resolution import HitResolver, separate
from countershift.core.arena import Arena
from countershift.core.clock import Clock, FixedStepClock
from countershift.core.config import Config
from countershift.core.events import Event, EventBus, EventKind, ev_mode_switch
from countershift.core.rng import Rng
from countershift.core.types import (
    BossMode,
    FightPhase,
    Outcome,
    Vec2,
    WorldSnapshot,
)
from countershift.entities.boss import Boss, BossStats
from countershift.entities.intent import InputSource, Intent
from countershift.entities.player import Player, PlayerStats
from countershift.entities.projectile import ProjectilePool
from countershift.utils.geometry import deg_to_rad, dot, length, normalize, rotate

DEFAULT_MAX_SECONDS = 90.0


@dataclass
class FightResult:
    """Everything an evaluation row needs, no more."""

    fight_id: str = ""
    seed: int = 0
    player_kind: str = "human"
    policy: str = "static"
    outcome: Outcome = Outcome.DRAW
    duration: float = 0.0
    # Named from the BOSS's point of view, because this is the boss's record of the fight.
    damage_dealt: float = 0.0  # boss -> player   (damage the player SUFFERED)
    damage_taken: float = 0.0  # player -> boss   (damage the player INFLICTED)
    style_counts: dict[str, int] = field(default_factory=dict)
    mode_counts: dict[str, float] = field(default_factory=dict)
    switches: int = 0
    hits_taken: int = 0
    hits_dealt: int = 0
    player_max_hp: float = 0.0
    boss_max_hp: float = 0.0
    time_to_50pct_boss_progress: float | None = None


class Fight:
    """Holds the world for one fight and advances it."""

    def __init__(
        self,
        cfg: Config,
        *,
        clock: Clock | None = None,
        bus: EventBus | None = None,
        player_controller: InputSource | None = None,
        player_kind: str = "human",
        policy: str = "static",
        seed: int = 0,
        fight_id: str = "",
        max_seconds: float = DEFAULT_MAX_SECONDS,
        replay_recorder=None,
    ) -> None:
        self.cfg = cfg
        fps = float(cfg.get("display.target_fps", 60)) or 60.0
        self.clock = clock or FixedStepClock(fixed_dt=1.0 / fps)
        self.bus = bus
        self.player_controller = player_controller
        self.player_kind = player_kind
        self.policy = policy
        self.seed = seed
        self.fight_id = fight_id
        self.max_seconds = max_seconds
        self.replay_recorder = replay_recorder

        self.rng = Rng(seed, "fight")
        self._mode_rng = self.rng.fork("modes")
        self.arena = Arena.from_config(cfg.section("arena"))
        self.player = Player(
            self._spawn_point("player", 0.5, 0.80),
            self.arena,
            PlayerStats.from_config(cfg.section("player")),
        )
        boss_stats = BossStats.from_config(cfg.section("boss"))
        boss_stats.telegraph_min = float(cfg.get("feel.telegraph_min_duration", 0.30))
        self.boss = Boss(self._spawn_point("boss", 0.5, 0.30), self.arena, boss_stats)
        self.projectiles = ProjectilePool(256)
        self.registry: BossModeRegistry = default_registry()

        # hooks that later milestones attach to
        self.on_step: Callable[[WorldSnapshot, float], None] | None = None
        self.on_telemetry_tick: Callable[[WorldSnapshot, float], None] | None = None
        self.on_ai_tick: Callable[[WorldSnapshot, float], None] | None = None

        self.player.on_attack = self._on_player_swing
        self._phase = FightPhase.WARMUP
        self._outcome: Outcome | None = None
        self._mode_ctx: ModeContext | None = None
        self._entered_mode: BossMode | None = None
        self._mode_state: dict = {}

        self.damage_dealt = 0.0
        self.damage_taken = 0.0
        self._time_to_50pct_boss_progress: float | None = None
        self.hits_taken = 0
        self.hits_dealt = 0
        self._mode_time: dict[str, float] = {}
        self.style_counts: dict[str, int] = {}
        self._emit(Event(EventKind.FIGHT_START, 0.0, {"boss": self.boss.stats.name}))

    def attach_ai(self, controller) -> None:
        """Attach the adaptation controller without changing the simulation loop."""
        self.on_ai_tick = controller.on_ai_tick
        self.policy = controller.policy.name

    # --- setup --------------------------------------------------------------
    def _spawn_point(self, which: str, fx: float, fy: float) -> Vec2:
        spawn = self.cfg.get(f"arena.spawn.{which}", [fx, fy]) or [fx, fy]
        jitter = float(self.cfg.get("arena.spawn.jitter_px", 0) or 0)
        jx = self.rng.uniform(-jitter, jitter) if jitter else 0.0
        jy = self.rng.uniform(-jitter, jitter) if jitter else 0.0
        return self.arena.clamp_point(
            (float(spawn[0]) * self.arena.width + jx, float(spawn[1]) * self.arena.height + jy),
            40.0,
        )

    def _emit(self, event: Event) -> None:
        if self.bus is not None:
            self.bus.emit(event)

    # --- the pipeline -------------------------------------------------------
    def step(self, intent: Intent | None = None) -> bool:
        """Advance one tick. Returns False when the fight is over."""
        if self._outcome is not None:
            return False

        dt = self.clock.tick()
        now = self.clock.now

        if self._phase == FightPhase.WARMUP and now >= self.boss.stats.intro_time:
            self._phase = FightPhase.ADAPTING
            self.boss.force_mode(BossMode.CHASE)
            self._entered_mode = None

        # 2. input
        if intent is None and self.player_controller is not None:
            intent = self.player_controller.poll(dt, self._last_snapshot())
        intent = intent or Intent()
        if self.replay_recorder is not None:
            self.replay_recorder.record(now, intent, self.boss.mode.value)

        # 3. player
        was_dodging = self.player.is_dodging
        self.player.update(intent, dt)
        if not was_dodging and self.player.is_dodging:
            self._emit(Event(EventKind.PLAYER_DODGE, now, {}))

        # 4. boss mode
        self._tick_boss(dt)

        # 4b. bodies cannot overlap (the player is pushed out of the boss)
        self.player.pos = separate(
            self.player.pos,
            self.player.stats.radius,
            self.boss.pos,
            self.boss.stats.radius,
            self.arena,
        )

        # 5. projectiles
        self.projectiles.update(dt, self.arena)

        # 6. hits (player swings resolve in their own callback; projectiles here)
        self._resolve_projectiles()

        # 7. outcome
        self._check_outcome(now)

        # 8/9/10. hooks (telemetry, AI) see a consistent snapshot
        snap = self.snapshot()
        if self.on_telemetry_tick is not None:
            self.on_telemetry_tick(snap, dt)
        if self.on_ai_tick is not None:
            self.on_ai_tick(snap, dt)
        if self.on_step is not None:
            self.on_step(snap, dt)

        self._mode_time[self.boss.mode.value] = self._mode_time.get(self.boss.mode.value, 0.0) + dt

        if now >= self.max_seconds and self._outcome is None:
            self._finish(Outcome.DRAW, now)
        return self._outcome is None

    def _tick_boss(self, dt: float) -> None:
        self.boss.tick_timers(dt)
        ctx = ModeContext(
            boss=self.boss,
            world=self._last_snapshot(),
            attack_melee=self._boss_melee,
            spawn_volley=self._boss_volley,
            slam_impact=self._boss_slam,
            rng=self._mode_rng,
            state=self._mode_state,
        )
        self._mode_ctx = ctx
        if self._entered_mode != self.boss.mode:
            self._mode_state.clear()  # fresh state per mode
            self.registry.get(self.boss.mode).on_enter(ctx)
            self._entered_mode = self.boss.mode
        mode_impl = self.registry.get(self.boss.mode)
        wanted = mode_impl.tick(ctx, dt)
        if wanted is not None and wanted != self.boss.mode:
            allowed, _reason = self.registry.can_enter(self.boss, wanted)
            if allowed:
                previous = self.boss.mode
                mode_impl.on_exit(ctx)
                self.boss.set_mode(wanted)
                self.boss.next_windup_required = True
                self._entered_mode = None  # entered on the next tick
                self._emit(ev_mode_switch(self.clock.now, previous, wanted, "mode self-exit"))

    def request_mode(
        self, mode: BossMode, reason: str = "", *, windup_required: bool = True
    ) -> bool:
        """Ask the boss to change mode from outside the FSM.

        This is the AI's single chokepoint (see docs/03): the policy, the debug cycle and
        the manual 1-4 keys all come through here, so behaviour is identical whichever
        is driving. The boss's own dwell/telegraph rules still apply.
        """
        if mode == self.boss.mode:
            return False
        allowed, _why = self.registry.can_enter(self.boss, mode)
        if not allowed:
            return False
        previous = self.boss.mode
        ctx = self._mode_ctx
        if ctx is not None:
            self.registry.get(previous).on_exit(ctx)
        self.boss.set_mode(mode)
        self.boss.next_windup_required = windup_required
        enter_ctx = self._mode_ctx or ModeContext(
            boss=self.boss,
            world=self._last_snapshot(),
            attack_melee=self._boss_melee,
            spawn_volley=self._boss_volley,
            slam_impact=self._boss_slam,
            rng=self._mode_rng,
            state=self._mode_state,
        )
        self._mode_state.clear()
        self.registry.get(mode).on_enter(enter_ctx)
        self._entered_mode = mode
        self._emit(ev_mode_switch(self.clock.now, previous, mode, reason or "request"))
        return True

    # --- boss actions (called by the modes) --------------------------------
    def _boss_melee(self, facing: Vec2, reach: float, arc_deg: float, damage: float) -> None:
        p = self.player
        self._emit(
            Event(
                EventKind.BOSS_ATTACK,
                self.clock.now,
                {"mode": self.boss.mode.value, "attack": "melee"},
            )
        )
        if HitResolver.melee_arc(self.boss.pos, facing, reach, arc_deg, p.pos, p.stats.radius):
            taken = p.apply_damage(damage, source=f"boss:{self.boss.mode.value}")
            if taken > 0:
                self.damage_dealt += taken
                self.hits_taken += 1
                self._emit(
                    Event(
                        EventKind.PLAYER_DAMAGED,
                        self.clock.now,
                        {"amount": taken, "source": self.boss.mode.value},
                    )
                )
                self._emit(
                    Event(
                        EventKind.BOSS_ATTACK_HIT,
                        self.clock.now,
                        {"amount": taken, "mode": self.boss.mode.value},
                    )
                )

    def _boss_volley(self, count: int, spread_deg: float) -> None:
        bs = self.boss.stats
        base = normalize(
            (self.player.pos[0] - self.boss.pos[0], self.player.pos[1] - self.boss.pos[1])
        )
        step = deg_to_rad(spread_deg)
        start = -step * (count - 1) / 2.0
        for i in range(count):
            direction = rotate(base, start + step * i)
            projectile = self.projectiles.spawn(
                pos=self.boss.pos,
                vel=(direction[0] * bs.projectile_speed, direction[1] * bs.projectile_speed),
                radius=bs.projectile_radius,
                damage=bs.projectile_damage,
                friendly=False,
            )
            if projectile is not None:
                self._emit(
                    Event(
                        EventKind.PROJECTILE_SPAWN,
                        self.clock.now,
                        {"mode": self.boss.mode.value, "index": i},
                    )
                )

    def _boss_slam(self, radius: float, damage: float, knockback: float) -> None:
        p = self.player
        self._emit(
            Event(
                EventKind.BOSS_ATTACK,
                self.clock.now,
                {"mode": BossMode.SLAM.value, "attack": "slam"},
            )
        )
        if HitResolver.within_radius(self.boss.pos, radius, p.pos, p.stats.radius):
            taken = p.apply_damage(damage, source="boss:slam")
            if taken > 0:
                self.damage_dealt += taken
                self.hits_taken += 1
                direction = normalize((p.pos[0] - self.boss.pos[0], p.pos[1] - self.boss.pos[1]))
                p.teleport(
                    (
                        p.pos[0] + direction[0] * knockback * 0.1,
                        p.pos[1] + direction[1] * knockback * 0.1,
                    )
                )
                self._emit(
                    Event(
                        EventKind.PLAYER_DAMAGED,
                        self.clock.now,
                        {"amount": taken, "source": "slam"},
                    )
                )
                self._emit(
                    Event(
                        EventKind.BOSS_ATTACK_HIT,
                        self.clock.now,
                        {"amount": taken, "mode": BossMode.SLAM.value},
                    )
                )

    # --- player actions -----------------------------------------------------
    def _on_player_swing(self, facing: Vec2) -> None:
        """Called once, on the frame the swing becomes live.

        Damage is resolved HERE rather than every tick of the active window: the active
        window lasts ~6 frames, so tick-based resolution would deal 6x damage.
        """
        self._emit(Event(EventKind.PLAYER_ATTACK, self.clock.now, {}))
        p, b = self.player, self.boss

        # Aim assist: if the boss is inside a forgiving cone around where you were
        # aiming, the swing turns to face it. Without this, a cursor parked even 40 deg
        # off means every single swing misses, which reads as "the game is broken"
        # rather than "I aimed badly". Deliberately a cone and not a snap — you still
        # have to be pointing at the boss.
        to_boss = (b.pos[0] - p.pos[0], b.pos[1] - p.pos[1])
        if length(facing) > 1e-6 and length(to_boss) > 1e-6:
            cos_angle = dot(normalize(facing), normalize(to_boss))
            if cos_angle >= math.cos(deg_to_rad(p.stats.auto_face_deg)):
                facing = normalize(to_boss)

        if not HitResolver.melee_arc(
            p.pos, facing, p.stats.attack_range, p.stats.attack_arc_deg, b.pos, b.stats.radius
        ):
            return
        was_shielded = b.is_shielded
        taken = b.apply_damage(p.stats.attack_damage, source="player")
        if was_shielded:
            self._emit(Event(EventKind.SHIELD_BLOCK, self.clock.now, {"amount": taken}))
            blocked = max(0.0, p.stats.attack_damage - taken)
            reflected = blocked * b.stats.shield_reflect_mult
            if reflected > 0.0:
                reflected_taken = p.apply_damage(reflected, source="boss:shield_reflect")
                if reflected_taken > 0:
                    self.damage_dealt += reflected_taken
                    self._emit(
                        Event(
                            EventKind.PLAYER_DAMAGED,
                            self.clock.now,
                            {"amount": reflected_taken, "source": "shield_reflect"},
                        )
                    )
        if taken > 0:
            self.damage_taken += taken
            if (
                self._time_to_50pct_boss_progress is None
                and self.damage_taken >= self.boss.stats.max_hp * 0.5
            ):
                self._time_to_50pct_boss_progress = self.clock.now
            self.hits_dealt += 1
            self._emit(Event(EventKind.PLAYER_ATTACK_HIT, self.clock.now, {"amount": taken}))
            self._emit(
                Event(EventKind.BOSS_DAMAGED, self.clock.now, {"amount": taken, "source": "player"})
            )

    def _resolve_projectiles(self) -> None:
        for proj in self.projectiles.hits(self.player.pos, self.player.stats.radius):
            if proj.friendly:
                continue
            taken = self.player.apply_damage(proj.damage, source="projectile")
            if taken > 0:
                self.damage_dealt += taken
                self.hits_taken += 1
                self._emit(Event(EventKind.PROJECTILE_HIT, self.clock.now, {"amount": taken}))

    # --- outcome ------------------------------------------------------------
    def _check_outcome(self, now: float) -> None:
        if self._outcome is not None:
            return
        if not self.boss.is_alive:
            self._emit(Event(EventKind.BOSS_DEATH, now, {}))
            self._finish(Outcome.PLAYER_WIN, now)
        elif not self.player.is_alive:
            self._emit(Event(EventKind.PLAYER_DEATH, now, {}))
            self._finish(Outcome.BOSS_WIN, now)

    def _finish(self, outcome: Outcome, now: float) -> None:
        self._outcome = outcome
        self._phase = FightPhase.FINISHED
        self._emit(Event(EventKind.FIGHT_END, now, {"outcome": outcome.value}))

    # --- readouts -----------------------------------------------------------
    def _last_snapshot(self) -> WorldSnapshot:
        return WorldSnapshot(
            t=self.clock.now,
            arena_w=self.arena.width,
            arena_h=self.arena.height,
            player=self.player.snapshot(),
            boss=self.boss.snapshot(),
            projectiles=self.projectiles.snapshots(),
            phase=self._phase,
        )

    def snapshot(self) -> WorldSnapshot:
        return self._last_snapshot()

    @property
    def is_over(self) -> bool:
        return self._outcome is not None

    @property
    def outcome(self) -> Outcome | None:
        return self._outcome

    @property
    def phase(self) -> FightPhase:
        return self._phase

    def result(self) -> FightResult:
        return FightResult(
            fight_id=self.fight_id,
            seed=self.seed,
            player_kind=self.player_kind,
            policy=self.policy,
            outcome=self._outcome or Outcome.DRAW,
            duration=round(self.clock.now, 3),
            damage_dealt=round(self.damage_dealt, 2),  # boss dealt to the player
            damage_taken=round(self.damage_taken, 2),  # boss took from the player
            mode_counts={k: round(v, 2) for k, v in self._mode_time.items()},
            style_counts=dict(self.style_counts),
            switches=self.boss.switch_count,
            hits_taken=self.hits_taken,
            hits_dealt=self.hits_dealt,
            player_max_hp=self.player.stats.max_hp,
            boss_max_hp=self.boss.stats.max_hp,
            time_to_50pct_boss_progress=self._time_to_50pct_boss_progress,
        )

    def run(self, max_seconds: float | None = None) -> FightResult:
        """Headless fast path: step until the fight ends or time runs out."""
        limit = max_seconds or self.max_seconds
        while not self.is_over and self.clock.now < limit:
            self.step()
        if self._outcome is None:
            self._finish(Outcome.DRAW, self.clock.now)
        return self.result()
