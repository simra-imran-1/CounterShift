# Am I on the right build?  (30 seconds)

Version numbers lie — two different builds both report `0.2.0`, and one of them still wants
a 100 MB install. Use this instead:

```bat
cd %USERPROFILE%\Downloads\CounterShift
dir scripts\doctor.py
```

| What you see | Meaning | What to do |
|---|---|---|
| `File Not Found` | **old build** — predates the dependency fix | download `CounterShift-latest.zip` and replace the folder |
| `scripts\doctor.py` is listed | **current build** | run `python scripts\doctor.py` |

Then, if you have it:

```bat
python scripts\doctor.py
```

It prints which build this is, what's installed, and actually runs a whole fight with no
window. You want to see:

```
version  0.2.0
build    slim (play extra, 2 packages)
  [ ok ] yaml     6.0.4
  [ ok ] pygame   2.6.1
  [ ok ] ran a full fight: boss_win after 7.5s
  [ ok ] window layer builds
READY. Play it:
```

Anything marked `[FAIL]` includes the fix on the next line. Copy the whole output to me if
you're stuck — it says exactly what's wrong in one screen.
