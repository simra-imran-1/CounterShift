import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from countershift.core.config import load_config
from countershift.modeling.dataset import CorpusBuilder, CorpusSpec
from countershift.play.corpus import SimulatedCorpusRunner


def main():
    frame = CorpusBuilder().build(CorpusSpec(n_fights=24), SimulatedCorpusRunner(load_config()))
    out = Path("reports") / "bot_feature_table.csv"
    out.parent.mkdir(exist_ok=True)
    frame.groupby("bot_kind").mean(numeric_only=True).to_csv(out)
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
