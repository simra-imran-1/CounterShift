# CounterShift — where we are

*A plain-language summary. No jargon, no checklist theatre.*

---

## The one-sentence version

**The fight works and you can play it.** The boss has four modes and you can beat it. What
doesn't exist yet is the "AI" part — the bit that watches how you play and changes the boss
to counter you. That's the next big chunk, and it belongs to Hamza and Shehryar.

---

## What actually exists right now

**A playable game.** Windows, mouse aim, one boss, four attack modes, health bars, a timer.
You fight, you win or you die.

**The four boss modes**, each visually different so you can tell them apart at a glance:

| Mode | What it does | What you do |
|---|---|---|
| **CHASE** | runs at you and swings | swing as it winds up, then step back |
| **RANGED** | backs off and fires three-shot volleys | keep moving sideways |
| **SHIELD** | blocks and counters | don't swing — wait ~1.3s for the drop, then hit it for double |
| **SLAM** | grows a red ring, then slams | get out of the ring, then run back in |

**Three difficulties**, built around how long the fight should last:

```bat
python scripts\run_game.py -d easy      :: about 30 seconds
python scripts\run_game.py -d medium    :: about 45 seconds
python scripts\run_game.py -d hard      :: about 75 seconds
```

**Training wheels that teach you.** A permanent line of controls in the corner, a one-word
banner in the middle of the screen (`SWING`, `BLOCKED`, `HIT IT NOW`, `GET OUT`), a plain
sentence under the boss bar telling you what this mode wants from you, and a white ring on
your character showing the exact instant you can dodge.

**A health check.** `python scripts\doctor.py` tells you which version you have and whether
it runs, without opening a window.

---

## How we got here (the short version)

1. **Skeleton first.** Every file and function existed with clear contracts before anyone
   wrote logic. Cost a bit of time, saved a lot — the three of us can now work in separate
   folders without colliding.
2. **Engine.** Movement, walls, hit detection, timing, config, 67 automated tests.
3. **The fight.** Player, boss, four modes, damage, dodging, win/lose.
4. **The window.** Everything above, drawn and playable.
5. **Then we played it — and that broke things.** Which is the useful part.

---

## The bugs playing it found (that tests hadn't)

These are worth remembering, because they're the reason the testing loop matters:

- **You dealt zero damage for a whole fight.** Your swing arc was too narrow and there was
  no aim assist, so a mouse cursor slightly off the boss meant *every* swing missed. Fixed:
  wider arc plus a forgiving auto-face. It went from 0 hits to 18 hits per 10 seconds.
- **The boss only ever used one mode.** The four-mode boss was, by default, a one-mode boss.
  It spent 66 of 67 seconds chasing. Fixed — it now cycles all four.
- **Dodging did nothing unless you were frame-perfect.** Pressing SPACE more than 0.18 s
  before a hit did exactly nothing, with no feedback. Now the window is drawn on screen.
- **Even perfect dodging couldn't keep up** — the boss swung faster than the dodge came back
  off cooldown. Slowed the boss's swing rhythm. (Your dodge itself is untouched.)
- **Difficulty was guessed, then measured.** My first guesses made "hard" last 7.6 seconds.
  There's now a script that measures how fast a player actually kills things and works
  backwards to the HP. The three difficulties land within 3% of their targets.

---

## What's built vs. what's missing

| Piece | Owner | Status |
|---|---|---|
| Engine (movement, walls, timing, config) | Simra | **done** |
| Playable fight + all four boss modes | Simra | **done** |
| Window, HUD, visuals, difficulty | Simra | **done** |
| Recording what the player does | Hamza | **done** |
| Classifying play style (aggressive / defensive / hit-and-run) | Hamza | **done** |
| Rules-based boss that counters your style | Shehryar | **done** |
| Boss that *learns* to counter you | Shehryar | **done** |
| Graphs, static-vs-adaptive comparison | Shehryar + Hamza | **implemented; regenerate reports** |

So: **steps 1–2 of the 8 in the plan are finished.** That's the part that needs to exist
before anyone else can start.

---

## What the others can start on right now

Hamza doesn't need to wait for anything. The fight already offers a hook that fires **20
times a second** with the current state of the world — position, speed, distance, who
attacked, who got hit. He can plug a recorder into it without touching a single file you own.

Same for Shehryar: there's one function, `request_mode()`, that changes the boss's mode. Any
policy — rules, bandit, Q-learning — drives the boss through that one door, so all four can
be swapped without the game noticing.

Both hooks already exist and are covered by tests.

---

## Honest open questions

- **Do the modes feel distinct enough?** Right now a timer picks them. Until Shehryar's
  policy is choosing them *based on your play*, we can't answer "does it counter me?" — the
  interesting question. That's not a bug, it's just not built yet.
- **Should each swing hurt more, but land less often?** Big damage numbers per hit would
  make "easy" less odd (right now easy is 1630 boss HP vs 520 for you — it works, but it
  reads strangely). Worth a conversation, not a solo decision.
- **Nobody has played it except one person.** Four sessions of feedback have fixed a lot, but a
  playtest from Hamza or Shehryar would probably find things we've gone blind to.

---

## The thing to fix before anything else

**Your GitHub still has the skeleton only.** Everything above exists on one laptop. If that
laptop dies tonight, all of it is gone — and Hamza and Shehryar can't start. See
`PUSH_TO_GITHUB.md`; it's four commands and takes about a minute.

---

## Commands, all in one place

```bat
python scripts\doctor.py            :: am I on the right version, does it run
python scripts\run_game.py -d easy  :: play, ~30s fight
python scripts\run_game.py -d medium
python scripts\run_game.py -d hard
python scripts\play_headless.py     :: watch a fight in the terminal, no window
pytest -q                           :: 67 automated tests
```

Controls: **WASD** move · **mouse** aim · **left click** attack · **Space** dodge ·
**P** pause · **R** restart · **Esc** quit.
