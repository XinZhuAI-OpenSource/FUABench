"""Strict answer decoding and per-task scores. No scalar across unrelated tasks."""

import math
from collections import defaultdict

import numpy as np

from ..protocol import strict_json


def number(x):
    return type(x) in (int, float) and -1e100 <= x <= 1e100


def decode(text, prompt):
    value = strict_json(text)
    query = prompt["query"]
    if not isinstance(value, dict) or value.keys() != query.keys():
        raise ValueError("wrong fields")
    for key, spec in query.items():
        a = value[key]
        if key == "peaks_ms":
            ok = (
                isinstance(a, list)
                and len(a) <= 500
                and all(number(x) and -5 <= x < 5 for x in a)
                and a == sorted(set(a))
            )
        elif isinstance(spec, list):
            ok = type(a) is type(spec[0]) and a in spec
        elif isinstance(spec, dict):
            ok = isinstance(a, list) and len(a) == len(spec["indices"])
            if ok and spec["complex"]:
                ok = all(isinstance(x, list) and len(x) == 2 and all(map(number, x)) for x in a)
            elif ok:
                ok = all(map(number, a))
            if ok and key == "risk":
                ok = a == sorted(a) and 0 <= a[0] <= a[-1] <= 1
        else:
            ok = number(a) and (key != "ttd_ms" or 0 < a <= 100)
        if not ok:
            raise ValueError("invalid " + key)
    if (
        prompt["task"] == "S01"
        and "mechanism" in value
        and (value["mechanism"] == "stable") != (value["unstable"] == 0)
    ):
        raise ValueError("inconsistent mechanism")
    return value


def matches(ref, pred):
    # Maximum cardinality, then minimum total time offset, in timestamp order.
    prev = [(0, 0.0)] * (len(pred) + 1)
    for target in ref:
        row = [(0, 0.0)]
        for j, t in enumerate(pred):
            best = max(prev[j + 1], row[-1])
            if abs(target - t) <= 0.2 + 1e-10:
                n, cost = prev[j]
                best = max(best, (n + 1, cost - abs(target - t)))
            row.append(best)
        prev = row
    n, cost = prev[-1]
    return n, -cost


def mean(seq):
    xs = [x for x in seq if x is not None]
    return float(np.mean(xs)) if xs else None


def ap(pairs):
    positives = sum(y for y, _ in pairs)
    if not 0 < positives < len(pairs):
        return None
    hits = 0
    score = 0.0
    groups = defaultdict(list)
    for y, p in pairs:
        groups[p].append(y)
    total = 0
    for p in sorted(groups, reverse=True):
        count = sum(groups[p])
        total += len(groups[p])
        hits += count
        score += count * hits / total
    return score / positives


def aggregate(task, rows, scales, *, variant=None):
    # Each row contains the private group, target and validated response.
    pairs = [(r["target"], r["prediction"]) for r in rows]
    if task == "E01":
        by_h = {}
        for i, h in enumerate((10, 20, 50, 100)):
            samples = [(y["risk"][i], p["risk"][i]) for y, p in pairs if y["risk"][i] is not None]
            by_h[h] = {
                "ap": ap(samples),
                "n": len(samples),
                "positives": sum(y for y, p in samples),
                "brier": mean((y - p) ** 2 for y, p in samples),
            }
        aps = [s["ap"] for s in by_h.values()]
        return {
            "metric": "macro_ap",
            "score": mean(aps) if None not in aps else None,
            "horizons": by_h,
            "ttd_mae_ms": mean(abs(y["ttd_ms"] - p["ttd_ms"]) for y, p in pairs if y["ttd_ms"] is not None),
        }
    if task in ("E06", "S01") or (task == "E07" and (not pairs or "has_elm" in pairs[0][0])):
        k, labels = (
            ("mode", "LH")
            if task == "E06"
            else ("has_elm", [0, 1])
            if task == "E07"
            else ("unstable", [0, 1])
        )
        matrix = [[sum(y[k] == i and p[k] == j for y, p in pairs) for j in labels] for i in labels]
        f1 = [2 * m[i] / (sum(m) + m[i] + matrix[1 - i][i]) for i, m in enumerate(matrix) if sum(m)]
        out = {"metric": "macro_f1", "score": mean(f1) if len(f1) == 2 else None, "matrix": matrix}
        if task == "S01":

            def overlap(y, p):
                a, b = [np.array([complex(*x) for x in z["mode"]]) for z in (y, p)]
                den = np.linalg.norm(a) * np.linalg.norm(b)
                return float(abs(np.vdot(a, b)) / den) if den else 0.0

            out.update(
                mode_overlap=mean(overlap(y, p) for y, p in pairs),
                deltaW_mae=mean(abs(y["deltaW"] - p["deltaW"]) for y, p in pairs if y["deltaW"] is not None),
            )
            if pairs and "mechanism" in pairs[0][0]:
                out["mechanism_accuracy"] = mean(y["mechanism"] == p["mechanism"] for y, p in pairs)
        return out
    if task == "E07":
        tp = ref = pred = 0
        err = 0.0
        for y, p in pairs:
            n, e = matches(y["peaks_ms"], p["peaks_ms"])
            tp += n
            err += e
            ref += len(y["peaks_ms"])
            pred += len(p["peaks_ms"])
        return {
            "metric": "event_f1",
            "score": 2 * tp / (ref + pred) if ref else None,
            "tp": tp,
            "fp": pred - tp,
            "fn": ref - tp,
            "peak_mae_ms": err / tp if tp else None,
        }

    errors = defaultdict(lambda: defaultdict(list))
    relative = defaultdict(list)
    for r, (y, p) in zip(rows, pairs):
        for k, v in y.items():
            if not isinstance(v, list):
                if v is not None:
                    errors[k][r["group"]].append((p[k] - v) ** 2)
                continue
            good = [j for j, x in enumerate(v) if x is not None]
            if not good:
                continue
            a, b = [np.array([z[j] for j in good], float) for z in (v, p[k])]
            errors[k][r["group"]].append(float(np.mean((a - b) ** 2)))
            if task == "S03":
                frames = 12 if k == "energy" else (3 if len(a) == 48 else 12)
                if len(a) % frames:
                    frames = 1
            else:
                frames = 1
            for target, delta in zip(a.reshape(frames, -1), (b - a).reshape(frames, -1)):
                den = np.linalg.norm(target)
                if den:
                    relative[k].append(float(np.linalg.norm(delta) / den))
    rmse = {k: mean(math.sqrt(mean(vals)) for vals in groups.values()) for k, groups in errors.items()}
    rel = {k: mean(vals) for k, vals in relative.items()}
    if task.startswith("S"):
        keys = ["deltaB_T"] if task == "S02" else ["psi", "u"]
        out = {
            "metric": "probe_relative_l2",
            "score": mean(rel.get(k) for k in keys),
            "relative_l2": rel,
            "rmse": rmse,
        }
        if task == "S03":
            out["gamma_mae_s_inv"] = mean(abs(y["gamma_s_inv"] - p["gamma_s_inv"]) for y, p in pairs)
        return out
    norm = {k: s / scales[k] for k, s in rmse.items() if k in scales}
    if task == "E03":
        if "psi" in rmse:
            groups = [{"ip", "pf", "cs"}, {"psi"}, {"lcfs_r", "lcfs_z"}]
            rest = set(rmse).difference(*groups)
            if rest:
                groups.append(rest)
        else:
            groups = [{"ip"}, {"lcfs_r", "lcfs_z"}, {"magnetic_axis_r", "magnetic_axis_z"}]
            rest = set(rmse).difference(*groups)
            if rest:
                groups.append(rest)
    elif task == "E02":
        if "psi" in rmse:
            groups = [{"psi"}]
        else:
            groups = [{"lcfs_r", "lcfs_z"}, {"magnetic_axis_r", "magnetic_axis_z"}]
            rest = set(rmse).difference(*groups)
            if rest:
                groups.append(rest)
    elif task == "E04":
        groups = [{"ti", "vi"} if variant == "ion" else {"te", "ne"}]
    else:
        groups = [set(rmse)]
    required = set.union(*groups) if groups else set()
    score = None
    if required and required <= norm.keys() and all(groups):
        score = mean(mean(norm[k] for k in group) for group in groups)
    return {
        "metric": "probe_train_nrmse",
        "score": score,
        "rmse": rmse,
        "nrmse": norm,
        "missing_scales": sorted(required - norm.keys()),
        "relative_l2": rel,
        "scored_windows": {k: sum(map(len, g.values())) for k, g in errors.items()},
    }
