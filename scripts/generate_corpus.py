"""Generate the reproducible labelled feature corpus used by the NB classifier."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main(argv=None) -> int:
    import argparse
    from countershift.core.config import Config
    from countershift.evaluation.harness import SweepRunner, SweepSpec
    from countershift.modeling.dataset import CorpusBuilder, CORPUS_COLUMNS

    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", type=int, default=24)
    parser.add_argument("--config", default="configs/base.yaml")
    args = parser.parse_args(argv)
    cfg = Config.load(args.config)
    root = Path("results") / "corpus_fights"
    spec = SweepSpec(
        policies=["static_chase", "static_ranged", "static_shield", "static_slam", "rule_based"],
        bots=["rusher", "kiter", "camper", "random"],
        seeds=list(range(args.seeds)),
        max_fight_seconds=float(cfg.get("evaluation.max_fight_seconds", 90.0)),
        save_logs=True,
        config_path=args.config,
        out_dir=str(root),
    )
    SweepRunner(spec).run()
    frame = CorpusBuilder.from_logs(root / "logs")
    frame = frame.reindex(columns=CORPUS_COLUMNS, fill_value=0)
    path = CorpusBuilder.write(frame, Path("assets/data/corpus_v1.2.0.csv"))
    print(f"wrote {len(frame)} windows to {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
