# Screenshots

Captured from the real app with `SDL_VIDEODRIVER=dummy` (see `scripts/capture_frames.py`),
so they are exactly what the game draws — not mockups.

| File | What it shows |
|---|---|
| `chase.png` | CHASE silhouette (spiked circle) closing in, hit burst, boss chip |
| `slam.png` | SLAM mid wind-up: the ring has grown to ~55% — this is the telegraph contract |
| `slam_early.png` | SLAM just started: same ring, small |
| `shield.png` | SHIELD silhouette with the front arc |
| `ranged.png` | RANGED diamond at range |

The AI panel says "observing…" because there is no classifier yet (M3/M5). That is
deliberate — decision D4 says the HUD never claims to know more than it does.
