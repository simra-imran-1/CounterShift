from countershift.core.types import PlayerStyle
from countershift.modeling.style_classifier import StyleEstimate, SmoothedStyleEstimator
from countershift.telemetry.features import FeatureVector, FEATURE_NAMES

class Fake:
    def __init__(self, values): self.values=iter(values)
    def predict(self, _):
        s,c=next(self.values); return StyleEstimate(s,c,{s:c},{})
def fv(t): return FeatureVector({n:0.0 for n in FEATURE_NAMES},t,t+1,20)
def test_single_outlier_does_not_switch_style():
    e=SmoothedStyleEstimator(Fake([(PlayerStyle.AGGRESSIVE,.9)]*2+[(PlayerStyle.DEFENSIVE,.9)]+[(PlayerStyle.AGGRESSIVE,.9)]*2)); [e.update(fv(i)) for i in range(5)]; assert e.stable_style == PlayerStyle.AGGRESSIVE
def test_sustained_change_switches_within_n_windows():
    e=SmoothedStyleEstimator(Fake([(PlayerStyle.DEFENSIVE,.9)]*5)); [e.update(fv(i)) for i in range(5)]; assert e.stable_style == PlayerStyle.DEFENSIVE
def test_low_confidence_is_rejected():
    e=SmoothedStyleEstimator(Fake([(PlayerStyle.DEFENSIVE,.1)]*5)); [e.update(fv(i)) for i in range(5)]; assert e.stable_style == PlayerStyle.UNKNOWN
def test_hold_time_is_tracked():
    e=SmoothedStyleEstimator(Fake([(PlayerStyle.AGGRESSIVE,.9)]*5)); [e.update(fv(i)) for i in range(5)]; assert e.hold_time >= 1
def test_unknown_is_permitted_during_warmup():
    e=SmoothedStyleEstimator(Fake([(PlayerStyle.UNKNOWN,.1)]*5)); [e.update(fv(i)) for i in range(5)]; assert e.stable_style == PlayerStyle.UNKNOWN
