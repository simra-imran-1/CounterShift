# How to play CounterShift (Windows)

Two things to get straight before anything else:

1. **The playable game is NOT in your repo yet.** Everything below was built after the
   bundle you downloaded, so your `CounterShift` folder is 5 commits behind. Step 1 fixes that.
2. **There is no `.exe` and nothing to double-click.** It is a Python project — you run it
   with a command, and a game window opens.

---

## Step 1 — get the new code

**`git pull` will say "Already up to date" and do nothing.** That is not a mistake: GitHub
still only has the old skeleton (commit `77ef5f4`). The playable game was committed in the
workspace afterwards but never pushed — so there is nothing for `git pull` to find. Pull
cannot help. You need to move commits directly from the bundle instead.

Open **Command Prompt** (`Win`, type `cmd`, Enter). Download **`countershift-patch.bundle`**
from the workspace into your Downloads folder (it is small — 233 KB — because it only
contains the five new commits), then:

```bat
cd %USERPROFILE%\Downloads\CounterShift
git fetch ..\countershift-patch.bundle main
git merge --ff-only FETCH_HEAD
```

Afterwards this should print `version = "0.2.0"`:

```bat
findstr version pyproject.toml
```

If it still says `0.1.0`, the fetch did not find the file — check the bundle really is in
`C:\Users\User\Downloads\` and spelled exactly `countershift-patch.bundle`.

**Optional, but do it:** push the new commits so Hamza and Shehryar can `git pull` normally
(no file copying) and the repo stops being behind:

```bat
git push -u origin main
```

---

## Step 2 — install (once)

```bat
cd %USERPROFILE%\Downloads\CounterShift
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[play]"
```

That installs **two** things: `pygame` and `PyYAML`. That is genuinely all the game needs.
(Do not use `[dev]` or `[all]` unless you're working on the ML side — those pull JupyterLab,
mypy and pyarrow, about 100 MB, and are useless for playing.)

> If the download dies partway with `ConnectionResetError` / `WinError 10054`, that's your
> connection dropping, not the project. Retry with:
> ```bat
> pip install --timeout 60 --retries 5 -e ".[play]"
> ```
> Or skip the project install entirely and just grab the two packages:
> ```bat
> pip install pygame pyyaml
> ```
> That works because `scripts/run_game.py` adds the project folder to the path itself.

Line 1 and 2 only need doing once. **You need line 2 (`activate`) every time you open a
new Command Prompt** — you'll know it worked because the prompt starts with `(.venv)`.

> `'python' is not recognized` → Python isn't installed or isn't on PATH. Install from
> python.org, and **tick "Add python.exe to PATH"** on the first screen.

---

## Step 3 — play

```bat
python scripts/run_game.py
```

A 960×600 window opens. That's the game.

| Key | Action |
|---|---|
| `W A S D` | move |
| mouse | aim |
| **left click** | attack |
| **`Space`** | dodge — 0.18 s invulnerable, 1.2 s cooldown |
| `P` | pause |
| `R` | restart (new fight) |
| `Esc` or `Q` | quit |
| `F1` | debug panel |
| `F2` | toggle "boss cycles its modes" — good for seeing all four without waiting |

First run, try this: **`python scripts/run_game.py --bot-demo`** — the boss cycles CHASE →
RANGED → SHIELD → SLAM on a timer, so you can see all four silhouettes and telegraphs
before you fight it properly.

### How to actually win

- Every attack has a **telegraph** (floor shape / arc / lane). That's your warning.
- **Do not attack into SHIELD** (blue, front arc). Wait ~1.3 s for it to drop — then the
  boss glows orange and takes **double damage**. That window is the whole game.
- When the **red ring** appears (SLAM), get out of it. Then walk back in — the boss is
  stuck in recovery afterwards.
- Space is not a panic button. 1.2 s cooldown; use it *as* a telegraph completes.

---

## Other ways to run it

```bat
python scripts/play_headless.py            :: the same fight in the terminal, no window
python scripts/play_headless.py --idle     :: stand still and watch yourself die
python -m countershift play                :: same as run_game.py
python -m pytest -q                        :: run the regression suite
```

If you prefer VS Code: **File → Open Folder →** your `CounterShift` folder, open a
terminal inside VS Code (`` Ctrl+` ``), and run the same commands. VS Code may offer to
select the `.venv` interpreter — say yes.

---

## If something breaks

| Symptom | Cause | Fix |
|---|---|---|
| `'python' is not recognized` | Python not installed / not on PATH | reinstall, tick "Add to PATH" |
| `ModuleNotFoundError: No module named 'pygame'` | venv not activated, or install skipped | `.venv\Scripts\activate` then `pip install pygame pyyaml` |
| `ConnectionResetError` / `WinError 10054` while installing | flaky connection mid-download | retry, or `pip install pygame pyyaml` (5 MB total) |
| `ModuleNotFoundError: No module named 'countershift'` | you ran from outside the project root | `cd` into the folder with `pyproject.toml` in it |
| `git pull` says "Already up to date" | GitHub is behind the workspace | use the patch bundle (Step 1) |
| `findstr version pyproject.toml` says 0.1.0 | you're on old code | patch bundle, or the full bundle |
| Window opens then closes instantly | an error printed in the terminal — read it | paste it to me |
| `fatal: not a git repository` | `.git` lost in download | full bundle below |
| `fatal: refusing to fetch into branch` | used `git fetch <bundle> main:main` while on main | use `git fetch <bundle> main` then `git merge --ff-only FETCH_HEAD` |

---

## If the patch route fails — full bundle

Download **`countershift-playable.bundle`** (349 KB, contains everything), then:

```bat
rmdir /s /q "%USERPROFILE%\Downloads\CounterShift"

cd %USERPROFILE%\Downloads
git clone countershift-playable.bundle CounterShift
cd CounterShift
git remote set-url origin https://github.com/simra-imran-1/CounterShift.git
git push -u origin main
```

Both routes were verified on a clean clone rolled back to exactly what your machine has:
version goes 0.1.0 → 0.2.0, the headless fight runs, and the 67 tests pass.

### Current release note

The current project version is 0.3.0. Use `python -m pytest -q` for the regression
suite; the adaptive default and medium-difficulty evaluation commands are documented
above.

### Why this keeps happening, and how to stop it

This sandbox has no GitHub credentials, so I can commit but never push — the gap between
"built" and "on GitHub" is real and it is on me to flag it. Two fixes, pick either:

- **You push after each session** (`git push -u origin main`). One command, and the repo
  becomes the source of truth again.
- **Or connect GitHub to this conversation** (Apps/Connectors → GitHub). Then I can push
  directly and you just `git pull`.

---

## What is still missing (so you're not surprised)

The boss currently cycles modes on a **timer**, and the HUD says **"observing…"** instead
of showing a player style. That is not a bug — the classifier and the adaptation policies
are Hamza's and Shehryar's halves and haven't been written yet. What you have is the
complete fighting game they plug into.
