"""CLI entrypoint. Every way of running CounterShift goes through here.

WHY THIS EXISTS
    One command surface for the team, so the README can list six commands and everyone
    (Windows laptops, the lab machines, CI) runs the same thing.

SUBCOMMANDS
    play       human vs. boss in a window          --policy rule_based --bot human
    watch      bot plays, you watch, AI panel on   --bot rusher --policy q_learning
    train      build the classifier corpus + fit   --fights 400
    eval       full sweep -> data/sweeps/<id>      --seeds 20 --workers 4
    curve      learning curve, one bot, N fights   --bot rusher --fights 30
    figures    regenerate every report figure      --sweep <run_id>
    replay     play back a recorded fight          --file replays/x.jsonl --speed 0.5
    selftest   run the test suite + a 5-fight smoke sweep

STATUS: STUB — argparse skeleton only; handlers raise NotImplementedError until the
corresponding subsystem lands. Order of implementation is in docs/08_roadmap.md.
"""

from __future__ import annotations

import argparse
import sys


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="countershift",
        description="Adaptive boss fight — observe the player, classify the style, counter it.",
    )
    p.add_argument("--config", default="base", help="config name or YAML filename")
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--headless", action="store_true", help="no window, fixed timestep")
    p.add_argument("--difficulty", choices=["easy", "medium", "hard"], default=None)

    sub = p.add_subparsers(dest="command", required=True)

    play = sub.add_parser("play", help="human vs. boss")
    play.add_argument("--policy", default="rule_based")
    play.add_argument("--record", action="store_true")
    play.add_argument("--no-record", action="store_true")
    play.add_argument("--fresh", action="store_true")
    play.add_argument("--difficulty", choices=["easy", "medium", "hard"], default=argparse.SUPPRESS)

    watch = sub.add_parser("watch", help="bot plays, you watch")
    watch.add_argument("--bot", default="rusher")
    watch.add_argument("--policy", default="q_learning")
    watch.add_argument("--speed", type=float, default=1.0)
    watch.add_argument(
        "--difficulty", choices=["easy", "medium", "hard"], default=argparse.SUPPRESS
    )
    watch.add_argument("--fresh", action="store_true")

    train = sub.add_parser("train", help="build corpus and fit the style classifier")
    train.add_argument("--fights", type=int, default=400)
    train.add_argument("--classifier", default="gnb", choices=["rule", "kmeans", "gnb", "rf"])
    train.add_argument(
        "--difficulty", choices=["easy", "medium", "hard"], default=argparse.SUPPRESS
    )

    ev = sub.add_parser("eval", help="headless sweep")
    ev.add_argument("--seeds", type=int, default=20)
    ev.add_argument("--workers", type=int, default=1)
    ev.add_argument("--policies", nargs="*", default=None)
    ev.add_argument("--bots", nargs="*", default=None)
    ev.add_argument("--difficulty", choices=["easy", "medium", "hard"], default=argparse.SUPPRESS)
    ev.add_argument("--tier", choices=["novice", "regular", "expert"], default="regular")

    curve = sub.add_parser("curve", help="sequential learning curve")
    curve.add_argument("--policy", default="q_learning")
    curve.add_argument("--bot", default="rusher")
    curve.add_argument("--fights", type=int, default=30)
    curve.add_argument(
        "--difficulty", choices=["easy", "medium", "hard"], default=argparse.SUPPRESS
    )
    curve.add_argument("--fresh", action="store_true")

    fig = sub.add_parser("figures", help="regenerate report figures")
    fig.add_argument("--sweep", default=None, help="sweep run id (defaults to newest run)")

    rep = sub.add_parser("replay", help="play back a recording")
    rep.add_argument("--file", required=True)
    rep.add_argument("--speed", type=float, default=1.0)
    rep.add_argument("--difficulty", choices=["easy", "medium", "hard"], default=argparse.SUPPRESS)

    sub.add_parser("selftest", help="tests + smoke sweep")

    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    handlers = {
        "play": _cmd_play,
        "watch": _cmd_watch,
        "train": _cmd_train,
        "eval": _cmd_eval,
        "curve": _cmd_curve,
        "figures": _cmd_figures,
        "replay": _cmd_replay,
        "selftest": _cmd_selftest,
    }
    return handlers[args.command](args)


# --- handlers (one liners once the subsystems exist) ------------------------ #
def _cmd_play(args) -> int:
    """Launch the window. Implemented at M2."""
    from countershift.core.config import load_config
    from countershift.render.app import App

    cfg = load_config(args.config).with_difficulty(getattr(args, "difficulty", None))
    overrides = {}
    if getattr(args, "boss_hp", None) is not None:
        overrides["boss.max_hp"] = args.boss_hp
    if getattr(args, "player_hp", None) is not None:
        overrides["player.max_hp"] = args.player_hp
    if overrides:
        cfg = cfg.with_overrides(overrides)
    recording = not getattr(args, "no_record", False) and args.policy != "debug"
    print(
        f"boss brain: {args.policy} | difficulty: "
        f"{cfg.get('difficulty.selected', cfg.get('difficulty.default', 'medium'))} | "
        f"recording: {'on' if recording else 'off'}"
    )
    app_kwargs = {
        "player_kind": "human",
        "debug_policy": args.policy == "debug",
        "policy": args.policy,
        "seed": args.seed,
        "record": recording,
    }
    if getattr(args, "fresh", False):
        app_kwargs["fresh"] = True
    app = App(cfg, **app_kwargs)
    result = app.run()
    if result is not None:
        print(f"\n  {result.outcome.value} after {result.duration:.1f}s\n")
    return 0


def _cmd_watch(args) -> int:
    """Bot plays, you watch. Bots land at M4; until then this is the debug cycle."""
    from countershift.core.config import load_config
    from countershift.render.app import App

    cfg = load_config(args.config).with_difficulty(getattr(args, "difficulty", None))
    app_kwargs = {
        "player_kind": args.bot,
        "debug_policy": args.policy == "debug",
        "policy": args.policy,
        "seed": args.seed,
    }
    if getattr(args, "fresh", False):
        app_kwargs["fresh"] = True
    app = App(cfg, **app_kwargs)
    app.run()
    return 0


def _cmd_train(args) -> int:
    """Build a corpus, fit the requested classifier, and save its artifacts."""
    import json
    from pathlib import Path

    import numpy as np

    from countershift.core.config import load_config
    from countershift.modeling.dataset import CorpusBuilder, CorpusSpec
    from countershift.modeling.evaluate_model import evaluate, leave_one_boss_policy_out
    from countershift.modeling.style_classifier import ClassifierFactory
    from countershift.play.corpus import SimulatedCorpusRunner

    cfg = load_config(args.config).with_difficulty(getattr(args, "difficulty", None))
    corpus_path = Path("assets/data") / f"corpus_v{cfg.get('meta.feature_schema', '1.2.0')}.csv"
    if corpus_path.exists():
        frame = CorpusBuilder.load(corpus_path)
    else:
        frame = CorpusBuilder().build(
            CorpusSpec(
                seed=args.seed,
                n_fights=args.fights,
                difficulty=getattr(args, "difficulty", None)
                or cfg.get("difficulty.default", "medium"),
            ),
            SimulatedCorpusRunner(cfg),
        )
        CorpusBuilder.write(frame, corpus_path)

    train, test = CorpusBuilder.split_by_fight(
        frame,
        float(cfg.get("modeling.corpus.test_frac", 0.25)),
        args.seed,
    )
    features, y, _ = CorpusBuilder.training_view(train)
    # Training is the one command allowed to construct an unfitted model;
    # live/evaluation paths fail loudly when the artifact is absent.
    model_cfg = cfg.with_overrides({"modeling.allow_unfitted": True})
    model = ClassifierFactory.build(args.classifier, model_cfg).fit(features.to_numpy(), y)
    model_dir = Path("models")
    model_dir.mkdir(parents=True, exist_ok=True)
    model.save(model_dir / "style_classifier.joblib")
    if hasattr(model, "normaliser"):
        model.normaliser.save(model_dir / "scaler.json")

    evaluation_test = test
    if "label_ambiguous" in evaluation_test.columns:
        evaluation_test = evaluation_test[~evaluation_test["label_ambiguous"].astype(bool)]
    if not evaluation_test.empty:
        values = evaluation_test[list(features.columns)].to_numpy(dtype=float)
        if hasattr(model, "normaliser"):
            values = model.normaliser.transform_array(values)
        if hasattr(model, "model"):
            predictions = model.model.predict(values)
        else:
            predictions = [
                model.predict(
                    __import__(
                        "countershift.telemetry.features",
                        fromlist=["FeatureVector"],
                    ).FeatureVector(dict(zip(features.columns, row, strict=False)), 0.0, 1.0, 20)
                ).style.value
                for row in values
            ]
        report = evaluate(evaluation_test.style_label.to_numpy(), np.asarray(predictions))
        lobo = leave_one_boss_policy_out(
            frame,
            lambda: ClassifierFactory.build(args.classifier, model_cfg),
            seed=args.seed,
        )
        report["lobo"] = lobo.to_dict(orient="records")
        Path("reports").mkdir(exist_ok=True)
        Path("reports/classifier_eval.json").write_text(
            json.dumps(report, indent=2), encoding="utf-8"
        )
        print(json.dumps(report, indent=2))
    print(f"saved {model_dir / 'style_classifier.joblib'}")
    return 0


def _cmd_eval(args) -> int:
    from countershift.core.config import load_config
    from countershift.evaluation.harness import SweepRunner, SweepSpec
    from countershift.evaluation.metrics import summarize

    cfg = load_config(args.config).with_difficulty(getattr(args, "difficulty", None))
    spec = SweepSpec(
        policies=list(args.policies or cfg.get("evaluation.policies", [])),
        bots=list(args.bots or cfg.get("evaluation.bots", [])),
        seeds=list(range(args.seeds)),
        workers=args.workers,
        max_fight_seconds=float(cfg.get("evaluation.max_fight_seconds", 90.0)),
        save_logs=bool(cfg.get("evaluation.save_logs", True)),
        config_path=args.config,
        out_dir=str(cfg.get("evaluation.out_dir", "data/sweeps")),
        difficulty=getattr(args, "difficulty", None) or cfg.get("difficulty.default", "medium"),
        tier=getattr(args, "tier", "regular"),
    )
    print(summarize(SweepRunner(spec).run()).to_string(index=False))
    return 0


def _cmd_curve(args) -> int:
    from countershift.evaluation.harness import LearningCurveRunner

    frame = LearningCurveRunner().run(
        args.policy,
        args.bot,
        args.fights,
        args.seed,
        config_path=args.config,
        difficulty=getattr(args, "difficulty", None),
        fresh=getattr(args, "fresh", False),
    )
    print(frame.to_string(index=False))
    return 0


def _cmd_figures(args) -> int:
    from pathlib import Path

    import pandas as pd

    from countershift.evaluation.plots import build_all

    if args.sweep:
        sweep = Path("data/sweeps") / args.sweep
    else:
        runs = sorted((Path("data/sweeps")).glob("*/index.csv"), key=lambda p: p.stat().st_mtime)
        if not runs:
            raise FileNotFoundError("no sweep found; run `python -m countershift eval` first")
        sweep = runs[-1].parent
    index = sweep / "index.csv"
    if not index.exists():
        raise FileNotFoundError(f"sweep index not found: {index}")
    outputs = build_all(pd.read_csv(index), Path("reports/figures"))
    for output in outputs:
        print(output)
    return 0


def _cmd_replay(args) -> int:
    """Replay a trace through the deterministic headless simulation.

    The GUI can be layered on later; the important public guarantee is that a replay
    consumes the recorded intents in order and produces a normal FightResult.
    """
    from pathlib import Path

    from countershift.core.config import load_config
    from countershift.core.events import EventBus
    from countershift.play.fight import Fight
    from countershift.play.replay import ReplaySource

    source = ReplaySource(Path(args.file))
    cfg = load_config(args.config).with_difficulty(getattr(args, "difficulty", None))
    fight = Fight(
        cfg,
        bus=EventBus(),
        player_controller=source,
        player_kind=source.header.player_kind,
        policy=source.header.policy,
        seed=source.header.seed,
    )
    while fight.step():
        if (
            source.frames
            and source.index >= len(source.frames)
            and fight.clock.now > source.frames[-1]["t"] + fight.clock.dt
        ):
            break
    result = fight.result()
    print(f"{result.outcome.value} after {result.duration:.3f}s")
    return 0


def _cmd_selftest(args) -> int:
    import subprocess

    tests = subprocess.run([sys.executable, "-m", "pytest", "-q"], check=False)
    if tests.returncode != 0:
        return tests.returncode
    from countershift.evaluation.harness import SweepRunner, SweepSpec

    frame = SweepRunner(
        SweepSpec(
            policies=["rule_based"],
            bots=["random"],
            seeds=[0],
            workers=1,
            out_dir="data/selftest",
        )
    ).run()
    if frame.empty or (frame["outcome"].astype(str) == "aborted").any():
        print("selftest smoke sweep contained an aborted fight", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
