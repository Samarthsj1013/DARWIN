"""Distribution tests and sequential detectors with explicit evidence records."""

from dataclasses import asdict, dataclass

import numpy as np
from river import drift
from river.drift.binary import DDM
from scipy.spatial.distance import jensenshannon
from scipy.stats import chi2_contingency, ks_2samp, wasserstein_distance


@dataclass(frozen=True)
class Evidence:
    detector: str
    signal: str
    category: str
    state: str
    reference_n: int
    current_n: int
    effect: float | None = None
    p_value: float | None = None
    adjusted_p: float | None = None
    statistic: float | None = None
    limitation: str = ""
    timestamp: str | None = None

    def record(self):
        return asdict(self)


def holm(pvalues):
    """Holm adjusted p-values for a single snapshot, preserving original order."""
    p = np.asarray(pvalues, dtype=float)
    if np.any(~np.isfinite(p)) or np.any((p < 0) | (p > 1)):
        raise ValueError("p-values must be finite and between 0 and 1")
    order = np.argsort(p)
    out = np.empty(len(p))
    prev = 0.0
    for rank, i in enumerate(order):
        prev = max(prev, (len(p) - rank) * p[i])
        out[i] = min(prev, 1.0)
    return out.tolist()


class Numerical:
    """Reference-fitted distribution tests with fixed quantile bins and explicit tails."""

    def __init__(
        self,
        signal,
        category="feature",
        minimum=100,
        bins=10,
        alpha=0.01,
        min_ks=0.10,
        min_psi=0.20,
        min_wasserstein=0.30,
        min_js=0.10,
    ):
        self.signal = signal
        self.category = category
        self.minimum = minimum
        self.bins = bins
        self.alpha = alpha
        self.limits = {"ks": min_ks, "psi": min_psi, "wasserstein": min_wasserstein, "js": min_js}
        self.reference = None
        self.edges = None
        self.scale = None

    def fit(self, values):
        x = np.asarray(values, dtype=float)
        x = x[np.isfinite(x)]
        if len(x) < self.minimum:
            raise ValueError("insufficient finite reference values")
        self.reference = x.copy()
        interior = np.unique(np.quantile(x, np.linspace(0, 1, self.bins + 1)[1:-1]))
        if np.all(x == x[0]):
            interior = np.array([np.nextafter(x[0], -np.inf), np.nextafter(x[0], np.inf)])
        self.edges = np.concatenate(([-np.inf], interior, [np.inf]))
        self.scale = max(float(np.std(x)), 1e-12)
        return self

    def reset(self):
        self.reference = None
        self.edges = None
        self.scale = None

    def evaluate(self, values, timestamp=None):
        if self.reference is None:
            raise ValueError("fit reference first")
        y = np.asarray(values, dtype=float)
        missing = int((~np.isfinite(y)).sum())
        y = y[np.isfinite(y)]
        if len(y) < self.minimum:
            return [
                Evidence(
                    name,
                    self.signal,
                    self.category,
                    "insufficient",
                    len(self.reference),
                    len(y),
                    limitation=f"missing={missing}",
                    timestamp=timestamp,
                )
                for name in self.limits
            ]
        ks = ks_2samp(self.reference, y, method="auto")
        a = np.histogram(self.reference, bins=self.edges)[0].astype(float)
        b = np.histogram(y, bins=self.edges)[0].astype(float)
        epsilon = 1e-6
        a = (a + epsilon) / (a.sum() + epsilon * len(a))
        b = (b + epsilon) / (b.sum() + epsilon * len(b))
        measures = {
            "ks": (float(ks.statistic), float(ks.pvalue)),
            "psi": (float(np.sum((b - a) * np.log(b / a))), None),
            "wasserstein": (float(wasserstein_distance(self.reference, y) / self.scale), None),
            "js": (float(jensenshannon(a, b, base=2)), None),
        }
        results = []
        for name, (effect, pval) in measures.items():
            hit = effect >= self.limits[name] and (pval is None or pval < self.alpha)
            results.append(
                Evidence(
                    name,
                    self.signal,
                    self.category,
                    "detection" if hit else "normal",
                    len(self.reference),
                    len(y),
                    effect,
                    pval,
                    None,
                    effect,
                    f"missing={missing}; thresholds are configurable, not universal",
                    timestamp,
                )
            )
        return results


class Categorical:
    def __init__(self, signal, minimum=100, min_js=0.10, alpha=0.01):
        self.signal = signal
        self.minimum = minimum
        self.min_js = min_js
        self.alpha = alpha
        self.reference = None

    def fit(self, values):
        self.reference = np.array(
            [
                "<MISSING>" if x is None or (isinstance(x, float) and np.isnan(x)) else str(x)
                for x in values
            ]
        )
        if len(self.reference) < self.minimum:
            raise ValueError("insufficient reference values")
        return self

    def reset(self):
        self.reference = None

    def evaluate(self, values, timestamp=None):
        if self.reference is None:
            raise ValueError("fit reference first")
        y = np.array(
            [
                "<MISSING>" if x is None or (isinstance(x, float) and np.isnan(x)) else str(x)
                for x in values
            ]
        )
        if len(y) < self.minimum:
            return [
                Evidence(
                    "categorical_js",
                    self.signal,
                    "feature",
                    "insufficient",
                    len(self.reference),
                    len(y),
                    timestamp=timestamp,
                )
            ]
        keys = sorted(set(self.reference) | set(y))
        a = np.array([(self.reference == k).sum() for k in keys])
        b = np.array([(y == k).sum() for k in keys])
        effect = float(
            jensenshannon(
                (a + 1e-6) / (a.sum() + 1e-6 * len(a)),
                (b + 1e-6) / (b.sum() + 1e-6 * len(b)),
                base=2,
            )
        )
        unseen = sorted(set(y) - set(self.reference))
        if len(keys) < 2:
            p = None
            statistic = None
            limitation = "constant category; chi-square undefined"
        else:
            stat, pvalue, _, expected = chi2_contingency(np.array([a, b]), correction=False)
            if np.any(expected < 5):
                p = None
                statistic = None
                limitation = "chi-square expected count below 5; not reported"
            else:
                p = float(pvalue)
                statistic = float(stat)
                limitation = ""
        limitation += f"; unseen={unseen}; missing is explicit category"
        js = Evidence(
            "categorical_js",
            self.signal,
            "feature",
            "detection" if effect >= self.min_js else "normal",
            len(self.reference),
            len(y),
            effect,
            None,
            None,
            None,
            limitation,
            timestamp,
        )
        chi = Evidence(
            "chi_square",
            self.signal,
            "feature",
            "insufficient"
            if p is None
            else ("detection" if p < self.alpha and effect >= self.min_js else "normal"),
            len(self.reference),
            len(y),
            effect,
            p,
            None,
            statistic,
            limitation,
            timestamp,
        )
        return [js, chi]


class Sequential:
    """River detectors consume values in arrival order; labels must arrive first."""

    def __init__(self, detector, signal, category="prediction", config=None):
        self.name = detector
        self.signal = signal
        self.category = category
        self.config = config or {}
        self.reset()

    def reset(self):
        constructors = {"adwin": drift.ADWIN, "page_hinkley": drift.PageHinkley, "ddm": DDM}
        if self.name not in constructors:
            raise ValueError("unsupported sequential detector")
        self.detector = constructors[self.name](**self.config)
        self.n = 0

    def update(self, value, timestamp=None):
        if not np.isfinite(value):
            raise ValueError("sequential value must be finite")
        if self.name == "ddm" and value not in (0, 1):
            raise ValueError("DDM requires binary errors")
        self.detector.update(bool(value) if self.name == "ddm" else float(value))
        self.n += 1
        state = (
            "detection"
            if self.detector.drift_detected
            else ("warning" if getattr(self.detector, "warning_detected", False) else "normal")
        )
        return Evidence(
            self.name,
            self.signal,
            self.category,
            state,
            0,
            self.n,
            limitation="sequential updates; label streams follow arrival order",
            timestamp=timestamp,
        )
