"""Metrik klasifikasi dan penolakan, dihitung dengan numpy (tanpa scikit-learn)."""
import numpy as np


def confusion(y_true: np.ndarray, y_pred: np.ndarray, n: int) -> np.ndarray:
    cm = np.zeros((n, n), dtype=np.int64)
    np.add.at(cm, (np.asarray(y_true), np.asarray(y_pred)), 1)
    return cm


def accuracy(cm: np.ndarray) -> float:
    total = cm.sum()
    return float(np.trace(cm) / total) if total else 0.0


def per_class_prf(cm: np.ndarray) -> list[tuple[float, float, float]]:
    out = []
    for k in range(len(cm)):
        tp, pred, true = cm[k, k], cm[:, k].sum(), cm[k, :].sum()
        p = tp / pred if pred else 0.0
        r = tp / true if true else 0.0
        f = 2 * p * r / (p + r) if p + r else 0.0
        out.append((float(p), float(r), float(f)))
    return out


def macro_f1(cm: np.ndarray, labels: list[int] | None = None) -> float:
    f1 = [f for _, _, f in per_class_prf(cm)]
    idx = range(len(f1)) if labels is None else labels
    return float(np.mean([f1[i] for i in idx])) if len(idx) else 0.0


def coverage_curve(conf, correct, thresholds) -> list[tuple[float, float, float]]:
    conf, correct = np.asarray(conf), np.asarray(correct).astype(bool)
    out = []
    for t in thresholds:
        acc = conf >= t
        n = int(acc.sum())
        out.append((float(t), n / len(conf) if len(conf) else 0.0, float(correct[acc].mean()) if n else 0.0))
    return out


def choose_threshold(conf, correct, thresholds) -> float:
    """Ambang yang memaksimalkan (benar diterima − salah diterima); seri → ambang terkecil."""
    conf, correct = np.asarray(conf), np.asarray(correct).astype(bool)
    best_t, best = None, None
    for t in sorted(thresholds):
        acc = conf >= t
        net = int((acc & correct).sum()) - int((acc & ~correct).sum())
        if best is None or net > best:
            best_t, best = float(t), net
    return best_t


def choose_threshold_precision(conf, correct, thresholds, target: float = 0.8, min_accepted: int = 10) -> float:
    """Ambang terkecil yang membuat foto yang dijawab minimal `target` benar (dan minimal `min_accepted` foto dijawab).
    Tidak ada yang memenuhi → ambang terbesar (model hampir selalu bilang "belum yakin")."""
    conf, correct = np.asarray(conf), np.asarray(correct).astype(bool)
    for t in sorted(thresholds):
        acc = conf >= t
        if acc.sum() >= min_accepted and correct[acc].mean() >= target:
            return float(t)
    return float(max(thresholds))


def precision_at_k(ranked_ids, relevant: dict, k: int) -> float:
    """Bagian dari k teratas yang berlabel relevan (label >= 1)."""
    return sum(relevant.get(i, 0) >= 1 for i in ranked_ids[:k]) / k


def ndcg_at_k(ranked_ids, relevant: dict, k: int) -> float:
    """NDCG dengan gain = label dan diskon log2(peringkat + 1). Tanpa label relevan → 0."""
    dcg = sum(relevant.get(i, 0) / np.log2(r + 2) for r, i in enumerate(ranked_ids[:k]))
    ideal = sum(g / np.log2(r + 2) for r, g in enumerate(sorted(relevant.values(), reverse=True)[:k]))
    return float(dcg / ideal) if ideal else 0.0
