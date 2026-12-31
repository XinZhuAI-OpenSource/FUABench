"""FusionBench v7 scorer. Scores are 0..100 with signed improvements and raw errors."""
from collections import defaultdict
import math
import numpy as np
from metrics import decode, mean, ap


def parse(raw, p):
    if raw is None:
        return {}, ['missing']
    try:
        a = decode(raw, p)
        if any(a[k] < 0 for k in ('edge_T', 'core_T', 'edge_core') if k in a):
            raise ValueError('negative strength')
        if 'energy' in a and min(a['energy']) < 0:
            raise ValueError('negative energy')
        return a, []
    except (ValueError, TypeError, OverflowError, RecursionError, KeyError) as e:
        return {}, [str(e)[:100]]


def clip(x):
    return 0.0 if x < 1e-12 else min(1.0, float(x))


def signed(loss, ref):
    return 1 - loss / ref if ref > 1e-14 else float(loss < 1e-14)


def emit(scores, w, **more):
    assert set(scores) == set(w) and abs(sum(w.values()) - 1) < 1e-8
    net = 100 * sum(w[k] * v for k, v in scores.items())
    return dict(
        score=100 * sum(w[k] * clip(v) for k, v in scores.items()),
        net_skill=net,
        signed_components=scores,
        weights=w,
        **more,
    )


def grouped(rows, values):
    groups = defaultdict(list)
    for r, v in zip(rows, values, strict=True):
        if v is not None:
            groups[r['group']].append(v)
    return mean(mean(x) for x in groups.values())


def binary(rows, key, positive):
    mat = [[0, 0, 0], [0, 0, 0]]
    for r in rows:
        i = int(r['target'][key] == positive)
        j = int(r['prediction'][key] == positive) if r['prediction'] else 2
        mat[i][j] += 1
    rec = [mat[i][i] / sum(mat[i]) if sum(mat[i]) else 0.0 for i in [0, 1]]
    f1 = mean(2 * mat[i][i] / (sum(mat[i]) + mat[0][i] + mat[1][i]) for i in [0, 1] if sum(mat[i]))
    return dict(matrix_with_invalid=mat, recall=rec, macro_f1=f1, informedness=sum(rec) - 1)


def risk(rows):
    detail = {}
    components = defaultdict(list)
    for j, h in enumerate([10, 20, 50, 100]):
        pairs = [(int(r['target']['risk'][j]), r['prediction']['risk'][j] if r['prediction'] else None) for r in rows]
        rate = mean(y for y, p in pairs)
        if not 0 < rate < 1:
            raise ValueError('single-class horizon')
        area = ap([(y, p if p is not None else (2 if not y else -1)) for y, p in pairs])
        brier = mean((y - p) ** 2 if p is not None else 1 for y, p in pairs)
        recall = mean(p is not None and p >= 0.5 for y, p in pairs if y)
        spec = mean(p is not None and p < 0.5 for y, p in pairs if not y)
        components['ap_skill'].append((area - rate) / (1 - rate))
        components['brier_skill'].append(signed(brier, rate * (1 - rate)))
        components['alarm'].append(recall + spec - 1)
        detail[h] = dict(prevalence=rate, ap=area, brier=brier, recall=recall, penalized_fpr=1 - spec)
    dt = [(r['target']['ttd_ms'], r['prediction'].get('ttd_ms')) for r in rows if r['target']['ttd_ms'] is not None]
    med = float(np.median([y for y, p in dt]))
    err = mean(abs(y - p) if p is not None else 100 for y, p in dt)
    const = mean(abs(y - med) for y, p in dt)
    components['time'] = [signed(err, const)]
    return emit(
        {k: mean(v) for k, v in components.items()},
        dict(ap_skill=0.25, brier_skill=0.35, alarm=0.25, time=0.15),
        horizons=detail,
        ttd_mae_ms=err,
        median_constant_ms=med,
        constant_mae_ms=const,
        n_events=len(dt),
    )


def norm(x):
    return float(np.linalg.norm(x))


def relative(a, b):
    na = norm(a)
    d = norm(a - b)
    return d / na if na > 0 else float(d > 0)


def mode_errors(a, b):
    t = a[:, 0] + 1j * a[:, 1]
    v = b[:, 0] + 1j * b[:, 1]
    nt = norm(t)
    nv = norm(v)
    if nv <= 1e-15 or nt <= 1e-15:
        return 1.0, 0.0, float(abs(nv - 1.0))
    norm_dev = float(abs(nv - 1.0))
    v_unit = v / nv
    t_unit = t / nt
    overlap = float(abs(np.vdot(t_unit, v_unit)))
    if np.count_nonzero(np.abs(v_unit) > 1e-12) <= 1:
        return 1.0, overlap, norm_dev
    side = norm(np.delete(t_unit, np.argmax(abs(t_unit))))
    err = norm(t_unit - v_unit * np.exp(-1j * np.angle(np.vdot(t_unit, v_unit))))
    dir_err = err / max(side, 1e-10)
    norm_penalty = max(0.0, norm_dev - 0.05)
    return min(1.0, dir_err + norm_penalty), overlap, norm_dev


def errors(t, r, pred):
    y = r['target']
    loss = {}
    raw = {}

    def add(k, values, scale, tag):
        vals = np.atleast_1d(values).astype(float)
        raw[k + '_' + tag] = float(vals.mean())
        loss[k] = float((np.minimum(vals / scale, 1.0) if t in ('S02', 'S03') else vals / np.hypot(vals, scale)).mean())

    for k in y:
        if k in ['unstable', 'edge_core']:
            continue
        a, b = np.asarray(y[k], float), np.asarray(pred[k], float)
        if t in ('E02', 'E03'):
            if k.endswith('_z'):
                continue
            if k in ('lcfs_r', 'magnetic_axis_r'):
                name = k[:-2]
                z = name + '_z'
                add(name, np.hypot(a - b, np.asarray(y[z]) - pred[z]), 0.05 if name == 'magnetic_axis' else 0.08, 'mean_distance_m')
            elif k == 'ip':
                add(k, abs(a - b), 50000.0, 'mae_A')
            else:
                add(
                    k,
                    abs(a - b),
                    dict(minor_radius=0.06, elongation=0.20, triangularity_lower=0.15, triangularity_upper=0.15)[k],
                    'mae_m' if k == 'minor_radius' else 'mae',
                )
        elif t in ('E04', 'E05', 'S04') and k != 'gamma_s_inv':
            n = (12 if k == 'energy' else 3) if t != 'E05' else 1
            rel = [relative(x, z) for x, z in zip(a.reshape(n, -1), b.reshape(n, -1))]
            add(k, rel, 0.5, 'frame_rel_l2')
            raw[k + '_rmse'] = norm(a - b) / math.sqrt(a.size)
            if n > 1:
                raw[k + '_final_rel_l2'] = rel[-1]
        elif t == 'S02':
            if k == 'mode':
                e, c, nd = mode_errors(a, b)
                add(k, e, 1.0, 'side_scaled_error')
                raw['mode_overlap'] = c
                raw['mode_norm_dev'] = nd
            else:
                add(k, relative(a, b), 0.5, 'relative_error')
                raw['deltaW_mae'] = float(abs(a - b))
        elif t == 'S03':
            add(k, relative(a, b), 0.5, 'rel_l2')
            if k == 'deltaB_T':
                z = np.vdot(a[:, 0] + 1j * a[:, 1], b[:, 0] + 1j * b[:, 1])
                if abs(z) > 0:
                    raw['deltaB_phase_abs_deg'] = float(abs(np.angle(z, deg=True)))
        elif k == 'gamma_s_inv':
            add(k, abs(a - b), 100.0, 'mae_per_s')
        else:
            raise ValueError(k)
    return loss, raw


def precompute(t, r):
    if t in ('E02', 'E03', 'E04', 'E05', 'S04'):
        r['ref_losses'] = {name: errors(t, r, pr)[0] for name, pr in r['predictors'].items()}


def grade(t, rows):
    if t == 'E01':
        return risk(rows)
    if t == 'E06':
        m = binary(rows, 'mode', 'H')
        return emit(dict(informedness=m['informedness']), dict(informedness=1.0), **m)
    if t == 'E07':
        m = binary(rows, 'has_elm', 1)
        return emit(dict(informedness=m['informedness']), dict(informedness=1.0), **m)
    parts = {}
    detail = {}
    raw = defaultdict(list)
    for r in rows:
        if r['prediction']:
            r['loss'], r['raw'] = errors(t, r, r['prediction'])
        else:
            r['loss'], r['raw'] = {}, {}
        for k, v in r['raw'].items():
            raw[k].append((r, v))

    def component(tag, subset, keys, use_ref=True):
        def measure(losses):
            return grouped(subset, [mean(loss.get(k, 1.0) for k in keys(r)) for r, loss in zip(subset, losses)])

        model = measure(r['loss'] for r in subset)
        refs = {name: measure(r['ref_losses'][name] for r in subset) for name in subset[0]['ref_losses']} if use_ref else {}
        denom = min(refs.values(), default=1.0)
        detail[tag] = dict(n=len(subset), loss=model, baselines=refs, ref=denom)
        parts[tag] = signed(model, denom)

    extra = {}
    if t in ('E02', 'E03'):
        w = (
            dict(lcfs=0.45, magnetic_axis=0.25, shape=0.30)
            if t == 'E02'
            else dict(lcfs=0.45, magnetic_axis=0.15, shape=0.20, ip=0.20)
        )
        for k in w:
            fields = ['elongation', 'triangularity_lower', 'triangularity_upper', 'minor_radius'] if k == 'shape' else [k]
            component(k, rows, lambda r: fields)
    elif t in ('E04', 'E05'):
        for v in sorted({r['variant'] for r in rows}):
            component(v, [r for r in rows if r['variant'] == v], lambda r: list(r['target']))
        w = {k: 1 / len(parts) for k in parts}
    elif t == 'S02':
        subset = [r for r in rows if r['matched']]
        if not subset:
            raise ValueError('no matched cases')
        extra['all_cases'] = binary(rows, 'unstable', 1)
        extra['matched'] = binary(subset, 'unstable', 1)
        parts['matched'] = extra['matched']['informedness']
        component('deltaW', rows, lambda r: ['deltaW'], False)
        component('mode', rows, lambda r: ['mode'], False)
        w = dict(matched=0.5, deltaW=0.25, mode=0.25)
    elif t == 'S03':
        w = dict(deltaB_T=0.45, xi_m=0.25, Phi_res_T=0.2, strength=0.1)
        for k in w:
            component(k, rows, lambda r: ['core_T', 'edge_T'] if k == 'strength' else [k], False)
        valid = [r['prediction'] for r in rows if r['prediction'] and r['prediction']['core_T'] > 0]
        extra['strength_ratio_checks'] = len(valid)
        extra['consistent_ratio_count'] = sum(
            math.isclose(p['edge_T'], p['core_T'] * p['edge_core'], rel_tol=0.01) for p in valid
        )
    elif t == 'S04':
        w = dict(psi=0.30, u=0.30, energy=0.15, growth=0.25)
        for k in w:
            component(k, rows, lambda r: ['gamma_s_inv' if k == 'growth' else k])
        diff = []
        for r in rows:
            p = r['prediction']
            if not p:
                continue
            m = np.array(p['energy'])[-12::2]
            if (m > 0).all():
                diff.append(float(abs(0.5 * np.polyfit(r['forecast_s'][-6:], np.log(m), 1)[0] - p['gamma_s_inv'])))
        extra['energy_growth_disagreement_per_s'] = mean(diff)
    else:
        raise ValueError(t)
    return emit(parts, w, losses=detail, raw_valid={k: grouped(*zip(*lst)) for k, lst in raw.items()}, **extra)
