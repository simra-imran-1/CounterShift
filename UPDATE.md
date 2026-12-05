# Do I have the latest? And what do I do with the zip?

## Is my `D:` folder up to date?

Run this in that folder:

```bat
cd /d D:\BSCS-SEMESTER-03\AI\project\CounterShift
dir scripts\calibrate_difficulty.py PLAY.bat
```

| What you see | Meaning |
|---|---|
| **File Not Found** | **Out of date.** Extract the new zip over it (below). |
| Both files listed | Up to date. Nothing to do. |

Don't use `python scripts\doctor.py` for this — an old copy has an old doctor, which will
happily tell you it's fine. `dir` doesn't lie.

---

## What to do with the zip

The zip is just a **folder in a box**. Extracting it into your existing folder replaces the
old files with the new ones.

**Important: the zip has no wrapper folder.** Its files sit at the very top, so you have to
tell it exactly which folder to go into. Extract it one level too high and you'll scatter 150
files loose into your project folder.

```bat
:: point it AT the CounterShift folder, not at the folder containing it
cd /d D:\BSCS-SEMESTER-03\AI\project
python -m zipfile -e %USERPROFILE%\Downloads\CounterShift-latest.zip CounterShift
```

That's it. `python -m zipfile` is built into Python, so there's nothing to install.

Then confirm it worked:

```bat
dir CounterShift\scripts\calibrate_difficulty.py CounterShift\PLAY.bat
```

Both files listed = you're current.

**Is it safe to extract over the top?** Yes — it overwrites files in place and deletes
nothing. Nothing of yours is in that folder but generated code. If you *had* edited files by
hand, copy them out first.

**Alternative if you prefer clicking:** open the zip in Explorer, select everything inside
it (`Ctrl+A`), copy, then paste into `D:\BSCS-SEMESTER-03\AI\project\CounterShift` and
choose "Replace the files in the destination". Same result.

---

## What's actually different in the new zip

The `D:` folder was extracted from the **first** zip, before four rounds of playtest fixes:

| Not in your `D:` folder | What it fixes |
|---|---|
| Aim assist + wider swing arc | you did 0 damage in a whole fight |
| Boss cycles all four modes | the four-mode boss only ever used CHASE |
| Dodge window drawn on screen | dodging silently failed unless frame-perfect |
| Slower boss swing rhythm | even perfect dodging couldn't keep up |
| `-d easy/medium/hard` | fight length now a real choice |
| Teaching HUD + big callouts | "I wasn't sure how to attack" |
| New layout + visuals | "the visuals aren't that pleasing" |
| `PLAY.bat` | double-click to play |
| These docs | so we stop having this conversation |

---

## Then, and only then, push

Once `dir scripts\calibrate_difficulty.py PLAY.bat` shows both files, follow
`PUSH_TO_GITHUB.md`. Pushing the old version would put a broken build on GitHub for Hamza
and Shehryar to clone — which is worse than not pushing yet.
