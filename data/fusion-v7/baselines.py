"""Blind reference predictors. Inputs are payloads only. Self-contained for v7 evaluation."""
import numpy as np


def _profile_keys(p):
    return ('te', 'ne') if p['variant'] == 'electron' else ('ti', 'vi')


def _profile_series(p, k):
    obs = p['observations'][k]
    axis = obs['axes'][1]
    slots = [j for _, j in p['query'][k]['indices'][:6]]
    assert len(slots) == len(set(slots)) == 6
    assert [j for _, j in p['query'][k]['indices']] == 3 * slots
    val = np.asarray(obs['values'], float)[:, [axis.index(j) for j in slots]]
    return np.asarray(obs['ms'], float), val


def _profile_forecast(p, extrapolate):
    ans = {}
    for k in _profile_keys(p):
        t, v = _profile_series(p, k)
        tt = np.asarray(p['query'][k]['ms'], float).reshape(-1, 6)
        a = np.empty_like(tt)
        for j in range(6):
            js = np.flatnonzero(np.isfinite(v[:, j]))
            if len(js) == 0:
                raise ValueError('Missing profile history for a query channel.')
            b = js[-1]
            a[:, j] = v[b, j]
            if extrapolate and len(js) > 1:
                i = js[-2]
                a[:, j] += (tt[:, j] - t[b]) * (v[b, j] - v[i, j]) / (t[b] - t[i])
        ans[k] = a.ravel().tolist()
    return ans


def persistence(p):
    """Carry forward the most recent finite reading of each requested channel."""
    return _profile_forecast(p, False)


def linear(p):
    """Two-point linear extrapolation using actual timestamps and no future observation."""
    return _profile_forecast(p, True)


def mast(p):
    # Uniform-arc ellipse, constant shape/axis and zero flux. No reference statistics fitted.
    th = np.linspace(0, 2 * np.pi, 1201)
    v = np.array([0.85 + 0.55 * np.cos(th), 0.94 * np.sin(th)])
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(v), axis=0))]
    r, z = [np.interp(np.arange(12) * s[-1] / 12, s, a) for a in v]
    prior = dict(
        magnetic_axis_r=0.85,
        magnetic_axis_z=0.0,
        lcfs_r=r,
        lcfs_z=z,
        minor_radius=0.55,
        elongation=1.7,
        triangularity_lower=0.35,
        triangularity_upper=0.35,
    )
    pred = {}
    for k, q in p['query'].items():
        if k in prior:
            pred[k] = np.resize(prior[k], len(q['indices'])).tolist()
        else:
            obs = p['observations'][k]
            pred[k] = [
                obs['values'][-1] if len(ix) == 1 else obs['values'][-1][obs['axes'][1].index(ix[1])]
                for ix in q['indices']
            ]
    return pred


def persistence_eq(p):
    anchor = p['efit_anchor']['values']
    return {k: ([p['observations']['ip']['values'][-1]] if k == 'ip' else anchor[k]) * 3 for k in p['query']}


def onehot(p):
    obs = p['observations']
    m = np.asarray(obs['m']['values'])
    q = obs['q']['values'][-1]
    n = obs['n']['values']
    ix = int(np.argmin(abs(m - round(n * q))))
    return [[int(j == ix), 0] for j in range(len(m))]


def fill(p, nearest=False):
    out = {}
    for k, s in p['query'].items():
        o = p['observations'][k]
        arr = np.array(o['values'], float)
        valid = np.isfinite(arr)
        if not valid.any():
            out[k] = [0.0] * len(s['indices'])
            continue
        vals = arr[valid]
        axes = np.asarray(np.meshgrid(*o['axes'], indexing='ij'))[:, valid].T
        scale = np.maximum(1.0, np.asarray(o['shape']) - 1.0)
        if p['variant'] == 'gap':
            scale[0] *= 4
        out[k] = []
        for ix in s['indices']:
            ds = np.sum(((axes - ix) / scale) ** 2, axis=1)
            j = np.argsort(ds, kind='stable')[: 1 if nearest else 6]
            out[k].append(float(np.average(vals[j], weights=1 / np.maximum(ds[j], 1e-14))))
    return out


def exponential(p, method='last'):
    o = p['observations']
    h = np.array(p['history_s'])
    dt = np.array(p['forecast_s']) - h[-1]
    e = np.array(o['energy']['values'])
    t = h[-1] - h[-2]
    slopes = np.log(e[-1] / e[-2]) / t
    if method == 'flat':
        slopes[:] = 0.0
    if method == 'fixed':
        slopes[:] = 1000.0
    gamma = float(slopes[0] / 2)

    def factor(x):
        return np.exp(np.clip(x, -80, 80))

    out = dict(gamma_s_inv=gamma, energy=(e[-1] * factor(dt[:, None] * slopes)).ravel().tolist())
    for k in ('psi', 'u'):
        a = o[k]
        v = np.asarray(a['values'][-1])
        axis = a['axes'][2]
        out[k] = [float(v[c, axis.index(i)] * factor(dt[j] * gamma)) for j, c, i in p['query'][k]['indices']]
    return out


def predictors(p):
    t = p['task']
    if t == 'E01':
        return {'constant': dict(risk=[0.5] * 4, ttd_ms=50)}
    if t == 'E02':
        return {'ellipse': mast(p)}
    if t == 'E03':
        return {'ellipse': mast(p), 'persist': persistence_eq(p)}
    if t == 'E04':
        return {'persist': persistence(p), 'linear': linear(p)}
    if t == 'E05':
        return {'idw': fill(p), 'nearest': fill(p, True)}
    if t == 'S01':
        return {'onehot': dict(mode=onehot(p), unstable=1, deltaW=0.0)}
    if t == 'S02':
        return {
            'zero': {
                k: ([[0.0, 0.0] for _ in v['indices']] if isinstance(v, dict) else 0.0)
                for k, v in p['query'].items()
            }
        }
    if t == 'S03':
        return {k: exponential(p, k) for k in ['last', 'fixed', 'flat']}
    if t == 'E06':
        return {'L': {'mode': 'L'}}
    if t == 'E07':
        return {'zero': {'has_elm': 0}}
    raise ValueError(t)
