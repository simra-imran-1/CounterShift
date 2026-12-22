"""Pygame window, main loop, and the thin pygame boundary.

WHY THIS EXISTS
    Exactly one module creates the window. Everything else is pure simulation. That rule
    is what lets headless evaluation run without a display and lets us unit-test gameplay
    on a machine with no graphics.

RESPONSIBILITIES
    * create/scale the window (fixed logical 960x600, letterboxed to the real window)
    * map mouse -> arena coordinates through that letterbox
    * own the main loop: fixed-timestep accumulator -> Fight.step -> render
    * pause (P), debug toggle (F1), restart (R), quit (Esc), remember my policy choice
    * never contain game logic

FIXED TIMESTEP
    Render at vsync, simulate at exactly 1/60 s with an accumulator, max 5 catch-up steps
    per frame. That is what makes the game deterministic enough for replay and keeps the
    simulation identical to headless.

TWO THINGS THIS APP DOES THAT ARE NOT OBVIOUS
    1. It hooks ``fight.on_step`` to convert combat events into *visual* effects (hitstop,
       shake, bursts). The simulation does not know FX exist.
    2. It fakes the boss's brain for now: until M6 lands, a small debug policy cycles the
       four modes on a timer so every mode is visible while playtesting. It is clearly
       labelled and never disguised as AI.
"""

from __future__ import annotations

from pathlib import Path

import pygame

from countershift.core.config import Config
from countershift.core.events import Event, EventBus, EventKind
from countershift.core.rng import Rng
from countershift.core.types import BossMode
from countershift.play.ai_controller import AIController
from countershift.play.bots import BotFactory
from countershift.play.fight import Fight
from countershift.play.observation import Observation
from countershift.policy.policies import build_policy
from countershift.render.arena_view import ArenaView
from countershift.render.hud import Hud, HudConfig
from countershift.render.input import KeyboardSource
from countershift.render.theme import METRICS, PALETTE, TIMING


class _Effects:
    """No-op effects object; the proposal uses simple shapes only."""
    def __init__(self, **kwargs): self.enabled = False
    def __getattr__(self, name): return lambda *args, **kwargs: None
    def hitstop_active(self, now): return False
    def shake_offset(self, now): return (0, 0)
    def clear(self): pass


class App:
    """Pygame application shell."""

    def __init__(
        self,
        cfg: Config,
        *,
        player_kind: str = "human",
        debug_policy: bool = False,
        seed: int = 0,
        record: bool | None = None,
        policy: str = "rule_based",
        fresh: bool = False,
    ) -> None:
        self.cfg = cfg
        self.debug_policy = debug_policy
        self.seed = seed
        # Adaptive human sessions are evidence by default; debug-cycle sessions
        # remain disposable unless explicitly requested.
        self.record = (policy != "debug" and not debug_policy) if record is None else record
        self.fresh = fresh
        self.player_kind = player_kind
        self.policy_name = policy

        pygame.init()
        pygame.display.set_caption("CounterShift")
        if not pygame.font.get_init():
            pygame.font.init()

        self.logical = pygame.Surface((METRICS.logical_w, METRICS.logical_h))
        self.screen = pygame.display.set_mode(
            (METRICS.logical_w, METRICS.logical_h), pygame.RESIZABLE
        )
        self.window = pygame.display.get_surface().get_size()
        self.render_clock = pygame.time.Clock()

        self.bus = EventBus(max_log=10_000)
        self.fx = _Effects(
            enabled=bool(self.cfg.get("display.fx_enabled", True)),
            shake_enabled=bool(self.cfg.get("display.screen_shake", True)),
            hitstop_enabled=bool(self.cfg.get("display.hitstop", True)),
        )
        self.hud = Hud(
            (METRICS.logical_w, METRICS.logical_h),
            HudConfig(
                show_ai_panel=True,
                show_fps=bool(self.cfg.get("display.show_fps", False)),
            ),
        )
        self._wire_events()

        self.fight = self._new_fight()
        self.arena_view = self._make_view()
        self.keyboard = KeyboardSource()
        self.paused = False
        self.running = True
        self.result = None
        self._debug_mode_idx = 0
        self._debug_mode_timer = 0.0

    # --- setup --------------------------------------------------------------
    def _new_fight(self) -> Fight:
        player_controller = None
        if self.player_kind != "human":
            player_controller = BotFactory.build(
                self.player_kind, Rng(self.seed, "app/bot"), self.cfg
            )
        fight = Fight(
            self.cfg,
            seed=self.seed,
            bus=self.bus,
            player_kind=self.player_kind,
            player_controller=player_controller,
            policy="debug_cycle" if self.debug_policy else self.policy_name,
        )
        fight.on_step = self._on_step  # FX hook (simulation stays unaware)
        logger = None
        if self.record:
            from countershift.telemetry.logger import FightLogger

            log_root = Path(self.cfg.get("telemetry.log.out_dir", "data/fights"))
            fight_id = f"human_{self.policy_name}_{self.seed}"
            logger = FightLogger(
                log_root,
                fight_id,
                {
                    "fight_id": fight_id,
                    "seed": self.seed,
                    "policy": self.policy_name,
                    "player_kind": self.player_kind,
                    "config_hash": self.cfg.cfg_hash(),
                    "feature_schema": self.cfg.get("meta.feature_schema", "1.2.0"),
                },
            )
        self.observation = Observation(self.cfg, bus=self.bus, logger=logger, session="human")
        self.observation.attach(fight)
        if not self.debug_policy:
            policy = self._build_policy()
            # --fresh forgets old learning once; later rounds keep what they learn.
            self.fresh = False
            controller = AIController(
                fight,
                policy,
                self.observation,
                self.cfg,
            )
            fight.attach_ai(controller)
            self.ai_controller = controller
        else:
            self.ai_controller = None
        return fight

    def _build_policy(self):
        """Build the boss brain and restore its saved Q-table when there is one."""
        policy = build_policy(self.policy_name, self.cfg, seed=self.seed)
        persist_path = self.cfg.get("policy.qlearning.persist", "")
        if (
            not self.fresh
            and persist_path
            and Path(persist_path).exists()
            and hasattr(policy, "load")
        ):
            policy.load(persist_path)
        return policy

    def _make_view(self) -> ArenaView:
        """Fit the arena into the framed stage between the two HUD bands."""
        from countershift.render.hud import ARENA_X, ARENA_Y, BOTTOM_BAND_H

        top = ARENA_Y
        bottom = METRICS.logical_h - BOTTOM_BAND_H - 8
        avail_w = METRICS.logical_w - ARENA_X * 2
        avail_h = bottom - top
        scale = min(avail_w / self.fight.arena.width, avail_h / self.fight.arena.height)
        offset = (
            ARENA_X + (avail_w - self.fight.arena.width * scale) / 2,
            top + (avail_h - self.fight.arena.height * scale) / 2,
        )
        return ArenaView(self.fight.arena, scale=scale, offset=offset)

    def _wire_events(self) -> None:
        def on_hit(ev: Event) -> None:
            t = ev.t
            amount = float(ev.data.get("amount", 0))
            self.fx.hitstop(t, TIMING.hitstop)
            self.fx.shake(t, TIMING.screen_shake_hit, 3.0)
            if ev.kind == EventKind.PLAYER_ATTACK_HIT:
                self.fx.burst(t, self.fight.boss.pos, PALETTE.telegraph, count=10)
            elif ev.kind == EventKind.PLAYER_DAMAGED:
                self.fx.burst(t, self.fight.player.pos, PALETTE.danger, count=8)
                self.fx.shake(t, TIMING.screen_shake_hit, 4.0)
            if bool(self.cfg.get("display.damage_numbers", True)) and amount >= 1:
                target = (
                    self.fight.boss.pos
                    if ev.kind == EventKind.PLAYER_ATTACK_HIT
                    else self.fight.player.pos
                )
                self.fx.floater(t, target, f"{amount:.0f}")

        def on_slam(ev: Event) -> None:
            self.fx.shake(ev.t, TIMING.screen_shake_slam, TIMING.shake_max_px)
            self.fx.burst(ev.t, self.fight.boss.pos, PALETTE.danger, count=18)

        def on_mode(ev: Event) -> None:
            self.fx.spawn(
                "burst",
                ev.t,
                ttl=0.3,
                pos=self.fight.boss.pos,
                color=(200, 200, 220),
                params={"count": 12},
            )

        self.bus.subscribe(EventKind.PLAYER_ATTACK_HIT, on_hit)
        self.bus.subscribe(EventKind.PLAYER_DAMAGED, on_hit)
        self.bus.subscribe(EventKind.SHIELD_BLOCK, on_hit)
        self.bus.subscribe(EventKind.MODE_SWITCH, on_mode)
        self.bus.subscribe(
            None, lambda ev: on_slam(ev) if ev.data.get("source") == "slam" else None
        )

    # --- FX hook ------------------------------------------------------------
    def _on_step(self, snap, dt: float) -> None:
        """Called by Fight after the world advanced. Visual-only reactions."""
        if snap.player.is_dodging:
            self.fx.trail(snap.t, snap.player.pos)

    # --- debug policy (placeholder until M6) --------------------------------
    def _debug_brain(self, dt: float) -> None:
        if not self.debug_policy or self.fight.is_over:
            return
        self._debug_mode_timer += dt
        if self._debug_mode_timer < 3.0:
            return
        self._debug_mode_timer = 0.0
        self._debug_mode_idx = (self._debug_mode_idx + 1) % 4
        target = [BossMode.CHASE, BossMode.RANGED, BossMode.SHIELD, BossMode.SLAM][
            self._debug_mode_idx
        ]
        self.fight.request_mode(target, reason="debug cycle (no AI yet)")

    # --- input --------------------------------------------------------------
    def _handle_events(self) -> bool:
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                return False
            if ev.type == pygame.KEYDOWN:
                if ev.key in (pygame.K_ESCAPE, pygame.K_q):
                    return False
                if ev.key == pygame.K_p:
                    self.paused = not self.paused
                elif ev.key == pygame.K_r:
                    self._restart()
                elif ev.key == pygame.K_F1:
                    self.hud.cfg.show_debug = not self.hud.cfg.show_debug
                elif self.result is not None and ev.key in (pygame.K_1, pygame.K_2, pygame.K_3):
                    self.observation.update_outcome(noticed_adaptation=ev.key - pygame.K_0)
                elif ev.key == pygame.K_F2:
                    self.debug_policy = not self.debug_policy
                    self._set_brain(self.debug_policy)
                elif (
                    ev.key in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4) and self.debug_policy
                ):
                    mode = [BossMode.CHASE, BossMode.RANGED, BossMode.SHIELD, BossMode.SLAM][
                        ev.key - pygame.K_1
                    ]
                    self.fight.request_mode(mode, reason="manual override")
            if ev.type == pygame.VIDEORESIZE:
                self.arena_view = self._make_view()
        return True

    def _set_brain(self, debug: bool) -> None:
        """Attach exactly one driver: debug cycling or the configured AI brain."""
        self.debug_policy = debug
        self.fight.on_ai_tick = None
        self.ai_controller = None
        if debug:
            self.fight.policy = "debug_cycle"
            return
        policy = self._build_policy()
        self.ai_controller = AIController(
            self.fight,
            policy,
            self.observation,
            self.cfg,
        )
        self.fight.attach_ai(self.ai_controller)

    def _aim_from_mouse(self) -> None:
        mx, my = pygame.mouse.get_pos()
        view = self.arena_view
        ax = (mx - view.offset[0]) / max(view.scale, 1e-6)
        ay = (my - view.offset[1]) / max(view.scale, 1e-6)
        px, py = self.fight.player.pos
        self.keyboard.set_aim((ax - px, ay - py))

    def _restart(self) -> None:
        self.seed += 1
        if hasattr(self, "observation"):
            if self.record:
                self.observation.close({"outcome": "restarted"})
            self.observation.detach()
        self.bus.reset()
        self.fx.clear()
        self.fight = self._new_fight()
        self.arena_view = self._make_view()
        self.result = None
        self.paused = False

    # --- main loop ----------------------------------------------------------
    def run(self) -> object | None:
        """Run the GUI and always finalize a recorded fight."""
        try:
            return self._run_loop()
        finally:
            if self.record and hasattr(self, "observation"):
                self.observation.close(
                    {
                        "outcome": (
                            self.result.outcome.value if self.result is not None else "quit"
                        ),
                        "duration": (
                            self.result.duration
                            if self.result is not None
                            else self.fight.clock.now
                        ),
                    }
                )

    def _run_loop(self) -> object | None:
        accumulator = 0.0
        fixed_dt = self.fight.clock.dt

        while self.running:
            dt = self.render_clock.tick(60) / 1000.0
            self.running = self._handle_events()
            if not self.running:
                break

            if not self.paused and self.result is None:
                self._aim_from_mouse()
                accumulator += dt
                steps = 0
                while accumulator >= fixed_dt and steps < 5:
                    if self.fx.hitstop_active(self.fight.clock.now):
                        self.fx.advance_real_time(fixed_dt)
                        accumulator -= fixed_dt
                        steps += 1
                        continue
                    intent = self.keyboard.poll(fixed_dt, self.fight.snapshot())
                    self._debug_brain(fixed_dt)
                    alive = self.fight.step(intent)
                    accumulator -= fixed_dt
                    steps += 1
                    if not alive or self.fight.is_over:
                        self.result = self.fight.result()
                        if self.ai_controller is not None:
                            persist_key = "policy.qlearning.persist"
                            persist_path = self.cfg.get(persist_key, "")
                            if persist_path and hasattr(self.ai_controller.policy, "save"):
                                self.ai_controller.policy.save(persist_path)
                        if self.record:
                            self.observation.close(
                                {
                                    "outcome": self.result.outcome.value,
                                    "duration": self.result.duration,
                                }
                            )
                        break
                self.fx.update(self.fight.clock.now)

            self._render()

        pygame.quit()
        return self.result

    def _render(self) -> None:
        now = self.fight.clock.now
        shake = self.fx.shake_offset(now)
        snap = self.fight.snapshot()

        self.logical.fill(PALETTE.bg)

        # camera shake: draw the world onto a copy and offset the blit
        world = pygame.Surface(self.screen.get_size())
        world.fill(PALETTE.bg)
        view = self.arena_view
        saved = view.offset
        view.offset = (saved[0] + shake[0], saved[1] + shake[1])
        view.draw(
            world,
            snap,
            self.fx,
            boss_stats=self.fight.boss.stats,
            player_stats=self.fight.player.stats,
        )
        view.offset = saved

        scaled = pygame.transform.smoothscale(world, (METRICS.logical_w, METRICS.logical_h))
        self.logical.blit(scaled, (0, 0))

        # HUD draws in logical space, unshaken — the interface must never wobble
        decision = self.ai_controller.last_decision if self.ai_controller else None
        ai_state = {
            "style": self._style(),
            "confidence": self.observation.confidence,
            "policy": self.fight.policy,
            "reason": decision.reason if decision else "observing",
            "features": self.observation.last_features.values,
            "switch_t": self.ai_controller.last_switch_t if self.ai_controller else None,
            "switch_reason": self.ai_controller.last_switch_toast if self.ai_controller else "",
            "learner": (
                self.ai_controller.policy.snapshot_state()
                if self.ai_controller and hasattr(self.ai_controller.policy, "snapshot_state")
                else {}
            ),
        }
        self.hud.draw(self.logical, snap, ai_state)
        self._draw_callout(snap)

        if self.result is not None:
            self.hud.draw_end(self.logical, self.result, "R restart   ·   Esc quit")
        elif self.paused:
            font = pygame.font.Font(None, 40)
            surf = font.render("PAUSED", True, PALETTE.text)
            self.logical.blit(surf, surf.get_rect(center=(METRICS.logical_w // 2, 200)))

        if self.debug_policy:
            self.hud.watermark(
                self.logical, "debug mode cycle"
            )

        if self.screen.get_size() != (METRICS.logical_w, METRICS.logical_h):
            scaled = pygame.transform.smoothscale(self.logical, self.screen.get_size())
            self.screen.blit(scaled, (0, 0))
        else:
            self.screen.blit(self.logical, (0, 0))
        pygame.display.flip()

    def _draw_callout(self, snap) -> None:
        """ONE big prompt for the thing that matters this instant.

        This is the answer to "I wasn't sure how to attack". At any moment the player
        should be able to read a single instruction without parsing anything: swing now,
        back off, or get out of the ring.
        """
        if self.fight.is_over or self.paused:
            return
        boss, player = snap.boss, snap.player

        # 1. standing in a slam ring that is about to fire
        if (
            boss.mode == BossMode.SLAM
            and boss.telegraph_active
            and boss.telegraph_fraction > 0.45
            and self._in_telegraph(snap)
        ):
            self.hud.banner(self.logical, "GET OUT", PALETTE.danger)
            return

        # 2. shield is down: the punish window
        if boss.is_vulnerable:
            self.hud.banner(
                self.logical,
                "HIT IT NOW",
                PALETTE.boss_vulnerable,
                "it takes double damage for a moment",
            )
            return

        # 3. swinging into a shield
        if boss.mode == BossMode.SHIELD and not boss.is_vulnerable:
            if self._in_melee(snap):
                self.hud.banner(self.logical, "BLOCKED", PALETTE.boss_shielded, "wait for the drop")
            return

        # 4. nothing else to say, and the player is in range and ready: prompt the attack
        if (
            self._in_melee(snap)
            and player.attack_cd_remaining <= 0
            and boss.mode in (BossMode.CHASE, BossMode.REPOSITION)
        ):
            self.hud.banner(self.logical, "SWING", PALETTE.player)

    def _in_melee(self, snap) -> bool:
        b, p = snap.boss, snap.player
        dx, dy = b.pos[0] - p.pos[0], b.pos[1] - p.pos[1]
        reach = self.fight.player.stats.attack_range + self.fight.boss.stats.radius
        return dx * dx + dy * dy <= reach * reach

    def _in_telegraph(self, snap) -> bool:
        b, p = snap.boss, snap.player
        dx, dy = b.pos[0] - p.pos[0], b.pos[1] - p.pos[1]
        r = self.fight.boss.stats.slam_radius
        return dx * dx + dy * dy <= (r + self.fight.player.stats.radius) ** 2

    def _style(self):
        return self.observation.style
