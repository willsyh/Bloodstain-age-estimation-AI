"""Age regression in log time, with conformal intervals and a domain check."""
from dataclasses import dataclass, field

import numpy as np
from sklearn.base import clone
from sklearn.ensemble import ExtraTreesRegressor
from sklearn.linear_model import RidgeCV
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import PolynomialFeatures, StandardScaler
from sklearn.svm import SVR

MAX_AGE_H = 1440.0
BIN_EDGES_H = (6.0, 24.0, 168.0)
MIN_BIN = 25


def features(lab, use_l=True):
    lab = np.atleast_2d(np.asarray(lab, float))
    L, a, b = lab.T
    cols = [a, b, np.hypot(a, b), np.degrees(np.arctan2(b, a))]
    return np.column_stack(([L] if use_l else []) + cols)


def candidates():
    """(name, use_l, estimator) for every configuration compared."""
    out = []
    for use_l in (True, False):
        tag = "Lab" if use_l else "ab"
        out += [
            (f"ridge2-{tag}", use_l, make_pipeline(
                StandardScaler(), PolynomialFeatures(2, include_bias=False),
                StandardScaler(), RidgeCV(np.logspace(-3, 3, 13)))),
            (f"svr-{tag}", use_l, make_pipeline(
                StandardScaler(), SVR(C=10, epsilon=0.05, gamma="scale"))),
            (f"extratrees-{tag}", use_l, ExtraTreesRegressor(
                100, min_samples_leaf=3, random_state=0)),
        ]
    return out


def to_log(age_h):
    return np.log1p(np.asarray(age_h, float))


def from_log(y):
    return np.expm1(np.clip(y, 0, np.log1p(MAX_AGE_H)))


def donor_oof(est, use_l, lab, y, donor):
    """Out-of-fold predictions where each donor is predicted by the others."""
    pred = np.empty(len(y))
    X = features(lab, use_l)
    for d in np.unique(donor):
        test = donor == d
        pred[test] = clone(est).fit(X[~test], y[~test]).predict(X[test])
    return pred


def _bins(y_pred):
    return np.digitize(from_log(y_pred), BIN_EDGES_H)


@dataclass
class AgeModel:
    name: str
    use_l: bool
    estimator: object
    alpha: float = 0.1
    halfwidth: np.ndarray = field(default=None)
    train_lab: np.ndarray = field(default=None)
    domain_limit: float = 0.0

    def fit(self, lab, age_h, donor, oof=None):
        lab, y, donor = np.asarray(lab, float), to_log(age_h), np.asarray(donor)
        if oof is None:
            oof = donor_oof(self.estimator, self.use_l, lab, y, donor)
        res, b = np.abs(y - oof), _bins(oof)
        self.halfwidth = np.array([
            self._quantile(res[b == k] if (b == k).sum() >= MIN_BIN else res)
            for k in range(len(BIN_EDGES_H) + 1)])
        self.estimator = clone(self.estimator).fit(features(lab, self.use_l), y)
        self.train_lab = lab
        gaps = [np.linalg.norm(lab[donor != d][None] - lab[donor == d][:, None], axis=2).min(1)
                for d in np.unique(donor)]
        self.domain_limit = float(np.quantile(np.concatenate(gaps), 0.99))
        return self

    def _quantile(self, res):
        n = len(res)
        return np.quantile(res, min(1.0, np.ceil((n + 1) * (1 - self.alpha)) / n))

    def predict(self, lab):
        """Return age, lower, upper (hours) and distance to the training colours."""
        lab = np.atleast_2d(np.asarray(lab, float))
        y = self.estimator.predict(features(lab, self.use_l))
        h = self.halfwidth[_bins(y)]
        dist = np.linalg.norm(self.train_lab[None] - lab[:, None], axis=2).min(1)
        return from_log(y), from_log(y - h), from_log(y + h), dist
