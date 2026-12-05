# GitHub issues — ready to paste

Three issues covering the first three milestones. Bodies are written to be pasted verbatim
as issue descriptions.

| File | Title to use | Labels |
|---|---|---|
| [`M1_core_simulation.md`](M1_core_simulation.md) | `M1 · Core simulation foundations (config, clock, rng, events, arena, geometry)` | `milestone:M1` `area:core` `priority:high` |
| [`M2_playable_fight.md`](M2_playable_fight.md) | `M2 · Playable fight — player, boss, four modes, hit resolution, render` | `milestone:M2` `area:sim` `area:render` `priority:high` |
| [`M3_observation.md`](M3_observation.md) | `M3 · Observation — sliding window, 10 features, fight logging` | `milestone:M3` `area:telemetry` `priority:high` |

## Create them with the CLI (fastest)

```bash
gh issue create --title "M1 · Core simulation foundations (config, clock, rng, events, arena, geometry)" \
  --body-file docs/issues/M1_core_simulation.md \
  --label "milestone:M1" --label "area:core" --label "priority:high"

gh issue create --title "M2 · Playable fight — player, boss, four modes, hit resolution, render" \
  --body-file docs/issues/M2_playable_fight.md \
  --label "milestone:M2" --label "area:sim" --label "area:render" --label "priority:high"

gh issue create --title "M3 · Observation — sliding window, 10 features, fight logging" \
  --body-file docs/issues/M3_observation.md \
  --label "milestone:M3" --label "area:telemetry" --label "priority:high"
```

## Or by hand

Issues → New issue → title from the table → paste the file content → add the labels.

## Labels to create first

Settings → Labels (or `gh label create`):

| Label | Colour | Meaning |
|---|---|---|
| `area:core` | `#2f5a5e` | core, utils |
| `area:sim` | `#2f5a5e` | entities, combat |
| `area:render` | `#5e4a2f` | render, theme, HUD, FX |
| `area:telemetry` | `#3f5e2f` | telemetry |
| `area:modeling` | `#4a4a68` | modeling |
| `area:policy` | `#5e2f45` | policy |
| `area:eval` | `#4a4a68` | evaluation |
| `milestone:M0` … `milestone:M12` | `#334` | one per roadmap milestone |
| `priority:high` | `#b33` | blocks the critical path |
| `gate` | `#e24e7e` | needs a human playtest before it can close |

## Notes

- **M2 carries the `gate` label.** It cannot close until a human outside the area owner has
  played the fight and given written feedback. That's the roadmap's M2 gate, and it is the
  cheapest insurance this project has.
- Keep issue bodies honest as work proceeds: edit the acceptance criteria if a decision
  changed (`docs/decisions.md`), rather than quietly not meeting one.
- Add the remaining milestones (M4–M12) as issues when M1 closes — three open issues is a
  board people read; twelve is a board people ignore.
