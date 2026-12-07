from pathlib import Path
import sys, argparse
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from countershift.modeling.dataset import CorpusBuilder
from countershift.modeling.evaluate_model import evaluate, plot_confusion, plot_robustness
from countershift.modeling.style_classifier import ClassifierFactory
def main():
    p=argparse.ArgumentParser(); p.add_argument("--corpus",default="assets/data/corpus_v1.1.0.csv"); p.add_argument("--classifier",default="gnb"); a=p.parse_args()
    df=CorpusBuilder.load(Path(a.corpus)); train,test=CorpusBuilder.split_by_fight(df); X,y,_=CorpusBuilder.training_view(train); model=ClassifierFactory.build(a.classifier).fit(X.to_numpy(),y)
    import numpy as np
    values=test[list(X.columns)].to_numpy()
    if hasattr(model,"normaliser"): values=model.normaliser.transform_array(values)
    pred=model.model.predict(values) if hasattr(model,"model") else [model.predict(__import__('countershift.telemetry.features',fromlist=['FeatureVector']).FeatureVector(dict(zip(X.columns,row)),0,1,20)).style.value for row in values]
    result=evaluate(test.style_label.to_numpy(),pred); Path("reports").mkdir(exist_ok=True); import json; Path("reports/classifier_eval.json").write_text(json.dumps(result,indent=2)); print(json.dumps(result,indent=2)); return 0
if __name__ == "__main__": sys.exit(main())
