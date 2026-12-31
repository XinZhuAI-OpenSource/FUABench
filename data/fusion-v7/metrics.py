"""Strict answer decoding and per-task scores. No scalar across unrelated tasks."""

import json
import math
from collections import defaultdict

import numpy as np


def strict_json(text):
    def unique(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError("duplicate JSON field")
        return obj

    def finite(x):
        if not math.isfinite(float(x)):
            raise ValueError("nonfinite JSON field")
        return float(x)

    return json.loads(text, object_pairs_hook=unique, parse_float=finite, parse_constant=finite)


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
