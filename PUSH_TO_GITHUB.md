# Getting this onto GitHub (so the others can see it)

## First, the situation

The folder on your `D:` drive came from a **zip file**, so it has **no `.git` history** —
it's just files. That means:

- `git pull` can't work there (nothing to pull into)
- `git push` can't work there (no repo)
- and pasting the folder over your old clone would **lose your commit history**

So do this instead. It turns the zip folder into a real repo that sits **on top of** your
existing GitHub commits, then pushes once. History is kept, files are new.

---

## Step 1 — tell git who you are (once, ever)

```bat
git config --global user.name "Simra Imran"
git config --global user.email "your-github-email@example.com"
```

---

## Step 2 — turn the folder into a repo

```bat
cd /d D:\BSCS-SEMESTER-03\AI\project\CounterShift

git init -b main
git remote add origin https://github.com/simra-imran-1/CounterShift.git
git fetch origin
git reset origin/main
git add -A
git commit -m "feat: playable fight - core, entities, combat, render, HUD, difficulty presets"
```

What each line does, since nothing here should be magic:

| Command | What it does |
|---|---|
| `git init -b main` | makes this folder a repo, on branch `main` |
| `git remote add origin ...` | points it at your GitHub repo |
| `git fetch origin` | downloads your existing commits (does **not** touch your files) |
| `git reset origin/main` | says "my starting point is your last commit" — files stay as they are |
| `git add -A` + `commit` | records everything as **one new commit on top** |

At this point `git log --oneline` should show your old commits **plus** the new one on top.

---

## Step 3 — push

```bat
git push origin main
```

If it asks for a password, GitHub stopped accepting account passwords in 2021. Use a
**Personal Access Token**: github.com → Settings → Developer settings → Personal access
tokens → Tokens (classic) → Generate new token → tick `repo` → copy it. Paste the token
where it asks for a password. It's shown once, so keep it somewhere.

If it says `Updates were rejected`, someone pushed after you fetched — run:

```bat
git pull --rebase origin main
git push origin main
```

---

## Step 4 — check it worked

Open https://github.com/simra-imran-1/CounterShift in a browser. You should see
`scripts/`, `countershift/`, `PLAY.bat` and a newer commit message at the top.

Then tell Hamza and Shehryar:

```bat
git clone https://github.com/simra-imran-1/CounterShift.git
cd CounterShift
pip install -e ".[play]"
python scripts/run_game.py -d medium
```

That's the whole handover. They get a playable game with one install.

---

## What NOT to commit

Already handled by `.gitignore` — `.venv/`, `__pycache__/`, `models/` and `data/fights/`
are excluded automatically, so nobody pushes a 100 MB virtualenv. Don't `git add -f`
anything in those folders.

---

## Alternative: don't bother with git on the D: drive

If the above feels like more trouble than it's worth, there's a slower but simpler option:
download **`countershift-playable.bundle`** from the workspace, and in your *old* clone
(the one that still has `.git`) run:

```bat
cd %USERPROFILE%\Downloads\CounterShift
git remote set-url origin https://github.com/simra-imran-1/CounterShift.git
git fetch ..\countershift-playable.bundle main
git merge --ff-only FETCH_HEAD
git push -u origin main
```

Both routes end in the same place. The first keeps you working on `D:`, which is where you
actually want the project.
