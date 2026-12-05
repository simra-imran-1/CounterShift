# CounterShift — Visuals & Feel

**Status:** skeleton (v0.1) · This doc is the style guide *and* the feel budget.
"Simple shapes" is an art-asset constraint, not an excuse to skip game feel.

---

## 1. Direction: "readable arcade"

Dark, low-saturation arena. Bright colours exist **only** to mean "pay attention".
Two hue families, one exception — nothing else gets to be loud:

| Element | Hue | Why |
|---|---|---|
| Player | cyan / teal | cool, ownable, "you" |
| Boss | magenta / amber | hot, threat |
| **Telegraphs** | amber → red | the one place brightness is a warning |
| Style/HUD chips | desaturated set | must never compete with a live threat |

Consequence for the code: `render/theme.py` is the only place colours live, and
`MODE_COLORS` / `STYLE_COLORS` are keyed by enum so nothing can drift.

## 2. Colour is never the only channel

Boss mode is encoded **twice — colour and silhouette** — because colour alone fails on a
projector, for colour-blind viewers, and in a compressed screen recording.

| Mode | Silhouette |
|---|---|
| CHASE | forward-spiked circle (3 spikes, leaning) |
| RANGED | rotated diamond with a visible barrel stub |
| SHIELD | circle with a heavy front arc, player-facing |
| SLAM | flat-bottomed hexagon + ground ring |
| REPOSITION | plain dim circle |

Silhouettes **morph** over the 0.35 s switch instead of popping — a hard cut reads as a
glitch, a morph reads as a decision.

## 3. The telegraph contract (the most important rule in the game)

> Every damaging attack shows a fully-formed telegraph on arena-floor space for at
> least 300 ms before it can damage.

Implementation requirements:
- Telegraph geometry matches the hit geometry *exactly* — drawn from the same numbers the
  hit test uses. No "looks like it should have missed".
- Growth uses **ease-out** so it snaps to full size at the end of the wind-up. That is what
  makes a wind-up feel dangerous instead of decorative.
- Escape is visible: the telegraph's outer edge is the boundary, and the player can read
  it from a distance.
- Enforced in code: `feel.telegraph_min_duration = 0.30`; `HitResolver` refuses to apply
  a damaging mode whose telegraph was shorter. Add a test for this.

## 4. Feel budget (all of it is primitives + a few hundred lines)

| # | Effect | Spec | Why it earns its place |
|---|---|---|---|
| 1 | **Hitstop** | 45 ms world freeze on confirmed hit | biggest single feel win per line of code |
| 2 | **Screen shake** | 2–3 px hit, 6 px slam, capped at 6 px, decaying | sells impact; must be toggleable (accessibility + recording) |
| 3 | **Dodge trail** | after-images decaying over 180 ms | communicates i-frames spatially, rewards correct reads |
| 4 | **Impact burst** | 8 short radial segments, 120 ms | contact feels physical |
| 5 | **Shield spark** | white fan on blocked hit (not red) | instantly readable: "that didn't work" |
| 6 | **Vulnerable glow** | pulsing outline + ground glow during punish windows | *teaches the counterplay*, which is the whole point of the boss design |
| 7 | **Mode-switch pulse** | 0.35 s floor vignette flash + HUD chip animation | deliberately theatrical: the adaptation must be visible in a recording |
| 8 | **Damage numbers** | small, floating, dimmed; off in eval mode | player feedback; clutters the AI panel, so toggle |
| 9 | **Low-HP vignette** | red pulse below 25% HP, both sides | pacing signal |

Rules: FX are a flat list of `(t0, ttl, kind, params)`, one update pass, one draw pass,
hard cap 512. **FX never mutate simulation state.** If an effect ever needs to change
gameplay, it belongs in the mode, not the renderer.

## 5. Timing constants ("the feel file")

From `configs/base.yaml → feel`:

```yaml
hitstop: 0.045          # 45 ms — below 30 is invisible, above 80 feels like a hitch
shake_hit: 0.10         # seconds
shake_slam: 0.28
telegraph_blink_hz: 3.0 # wind-up pulse rate
telegraph_min_duration: 0.30
death_slowmo: 0.70      # time scale on the kill
chip_fade: 0.25
mode_switch_pulse: 0.35
intro_time: 1.10        # boss "wake up" beat
```

These are *separate from balance numbers* on purpose: one file changes how it feels, the
other changes how hard it is. Never tune them in the same commit.

## 6. HUD — information design

```
┌────────────────────────────────────────────────────────────────────────────┐
│ THE ADAPTIVE   ███████████░░░░░  P2     FIGHT 00:42        ● AGGRESSIVE .82 │  T1
│                                                                            │
│                              ( arena )                                     │
│                                                                            │
│ ┌ AI ───────────────────────┐            ┌ YOU ─────────────────────────┐  │ T2/T3
│ │ MODE   SHIELD  ▸ 0.4s     │            │ ████████████░░░░░░  84 hp    │  │
│ │ d 142px   atk 1.7/s       │            │ dodge ▓▓▓░░  atk ready       │  │
│ │ idle .21  vol 38px        │            │                              │  │
│ │ POLICY bandit_ucb  eps.15 │            │                              │  │
│ │ ▸ exploring               │            │                              │  │
│ └───────────────────────────┘            └──────────────────────────────┘  │
└────────────────────────────────────────────────────────────────────────────┘
F1 = full debug: feature vector, Q-table / bandit means, guard blocks, event ticker
```

**Hierarchy**
- **Tier 1 (always, large):** boss HP · boss mode · player HP · player style.
- **Tier 2 (always, small):** confidence, distance, attack rate, dodge cooldown.
- **Tier 3 (F1 only):** full features, policy internals, guard counters, event ticker.

**The one non-negotiable HUD principle:** every number shown must be a number the code
actually uses. No decorative meters. If it is on screen, an evaluator can ask about it and
the answer is in the logs.

## 7. The four story beats the HUD has to sell

A viewer remembers these, so budget time for them:

1. **Style change** → chip cross-fades + one plain-language reason
   ("kept closing distance · attacking often → AGGRESSIVE").
2. **Mode change** → chip pulses, boss outline *and* silhouette change, floor pulse.
3. **Exploration** → the chip says "exploring" in dim text, so a strange choice is
   explained rather than looking like a bug.
4. **Punish window** → highlighted; the player learns the counterplay, and the loop closes.

## 8. Readability checklist (test before every demo)

- [ ] Every damaging attack telegraphs ≥ 300 ms, and was measured, not eyeballed.
- [ ] Silhouettes differ by mode at 50% window scale on a projector.
- [ ] The AI panel is legible from 3 m away at 1080p.
- [ ] Screen shake off → still fully readable (recording + accessibility path).
- [ ] Colours distinguishable in a greyscale screenshot (simulate it).
- [ ] No two FX fire on the same frame in a way that hides the telegraph.
- [ ] A 40-second clip with no commentary is understandable.

## 9. Performance targets

| Target | Budget |
|---|---|
| Render | 60 fps at 1080p windowed, <8 ms/frame |
| Sim | <0.5 ms/tick |
| Headless fight (60 s) | <10 ms |
| FX update | <0.2 ms/frame at 100 live effects |
| Feature extraction | <1 ms per extraction at 20 Hz |

Headless speed is a *feature*: it is what lets us run 840-fight sweeps between lectures.
