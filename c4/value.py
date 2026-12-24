"""Predict the downstream return from a paid experiment, including re-fitting and re-pricing."""

import json
import numpy as np
from sklearn.ensemble import ExtraTreesRegressor
from learn import ROOT, batches, FRACTIONS
from policy import sizes, menu, values


def records():
    return [json.loads(l) for l in (ROOT / "archive4.jsonl").read_text().splitlines()]


class Pricing:
    def __init__(self, history):
        self.pairs = [(i, r) for t in history for i, r in enumerate(t["rows"])]
        self.x = np.array([r["x"] for i, r in self.pairs])
        self.rates = np.array(
            [np.array(r["bad"]) / sizes(r["x"][4])[i] for i, r in self.pairs]
        )
        self.model = ExtraTreesRegressor(
            n_estimators=96,
            min_samples_leaf=5,
            max_features=0.65,
            random_state=801,
            n_jobs=1,
        ).fit(self.x, np.minimum(1.0, self.rates / 0.10))
        self.leaf = self.model.apply(self.x)

    def quote(self, x, i):
        n = int(x[4])
        # Pay attention to the newly observed validation errors, not only the pilot.
        leaves = self.model.apply([x])
        eq = self.leaf == leaves
        votes = (eq / eq.sum(axis=0)).mean(axis=1)
        ids = np.flatnonzero(votes > 0)
        arms = menu(n)
        indices = np.flatnonzero(arms[:, 0] == i)
        table = values(n)
        arms = arms[indices]
        K = np.rint(self.rates[ids][:, arms[:, 1]] * arms[:, 2]).astype(int)
        val = table[indices, np.minimum(K, table.shape[1] - 1)]
        price = votes[ids] @ val
        j = int(np.argmax(price))
        _, fq, M, m, e = arms[j].tolist()
        return dict(
            k=batches(n)[i], M=M, m=m, e=e, post=float(price[j]), q=FRACTIONS[fq]
        )


class Oracle:
    """An estimated value function, with no access to holdout outcomes."""

    def __init__(self):
        data = [
            json.loads(l) for l in (ROOT / "crossfit.jsonl").read_text().splitlines()
        ]
        self.price = Pricing(records())
        self.X = np.array([t["x"] for t in data])
        self.Y = np.array([t["v"] for t in data])
        self.gain = ExtraTreesRegressor(
            n_estimators=192,
            min_samples_leaf=5,
            max_features=0.80,
            random_state=691,
            n_jobs=1,
        ).fit(self.X, self.Y)
        self.leaves = self.gain.apply(self.X)

    def pilot_values(self, x):
        n = x[4]
        match = self.leaves == self.gain.apply([x])
        w = (match / match.sum(axis=0)).mean(axis=1)
        # Adjust the analogue's attainable return for the different fixed audit overhead.
        top = np.maximum(0.02, (self.X[:, 4] - 48 - 32) / self.X[:, 4])
        scaled = self.Y * np.clip(((n - 48 - 32) / n) / top, 0.65, 1.4)[:, None]
        f = w @ scaled
        now = self.price.quote(x, 0)
        f[0] = 0.5 * f[0] + 0.5 * now["post"]
        for j, k in enumerate(batches(n)):
            f[j] = min(f[j], (n - 48 - k - 28) / n)
        # Uneven archives can distort tiny differences. Prefer a moderate batch on near-ties.
        pick = int(np.argmax(f))
        if f[1] + 0.012 >= f[pick] and pick == 2:
            pick = 1
        if f[0] + 0.006 >= f[pick] or max(f) < 0.012:
            pick = 0
        return f.tolist(), pick
