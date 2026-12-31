"""Project pilot NPZ pairs and confirmed edge windows onto a public wire format."""

import json
from hashlib import sha256

import numpy as np

from ..protocol import strict_json
from . import SCHEMA

SYSTEM = (
    "You are a fusion physicist. Infer the answer from this observation alone. "
    "Do not call tools, run code, use calculators, or search the web. "
    "Return exactly one JSON object matching query, without prose or extra keys. "
    "Use finite numbers. Input null means missing. Indices are zero based. "
    "Observations give the selected indices on each original axis and nested values. "
    "For each query with indices return a flat list in the listed tuple order. "
    "Each complex element is [real,imaginary]. Scalars have no indices."
)
_FORBIDDEN_PAYLOAD_KEYS = {"shot", "family", "target", "file", "mask", "cut_ms"}
INSTRUCTIONS = {
    "E01": "Predict cumulative disruption probabilities at horizon_ms (nondecreasing), and conditional time to disruption within 100 ms.",
    "E02": "Reconstruct the simultaneous MAST EFIT equilibrium from magnetic diagnostics.",
    "E03": "Predict future MAST equilibrium and currents conditional on the supplied actuator replay.",
    "E04": "Forecast MAST radial profiles conditional on the supplied actuator replay.",
    "E05": "Recover the missing diagnostic values at the requested locations using this offline window.",
    "E06": "Classify confinement over the central [-5,5) ms as L or H.",
    "E07": "Locate ELM main peaks in [-5,5) ms. Prefer m, then u and r. Return sorted unique relative times in ms, [] for none.",
    "S02": "Predict DCON stability, mechanism, minimum deltaW and its normalized complex eigenvector in m order. Global phase is arbitrary.",
    "S03": "Predict GPEC total complex field and displacement [Z,R,component] (R,phi,Z), resonant spectra and response strengths.",
    "S04": (
        "Forecast fixed-boundary linear 2/1 tearing in JOREK. eq rows: psi,u,zj,omega,rho,T. "
        "psi,u axes: frame, n=1 cos/sin, node. Energy: magnetic, kinetic. "
        "gamma_s_inv is half the final six-frame log magnetic energy slope per second."
    ),
}
EDGE_UNITS = (
    "overview spans [-40,40) ms: D-alpha r,m,u = HM10/R,HM10/T,HU10/T (V), "
    "0.2 ms min/max pairs. ip (kA), ne (1e19 m^-2) are 0.5 ms medians, optional w (kJ) "
    "5 ms medians. detail uses the relative ms axis."
)
EQ = "psi lcfs_r lcfs_z magnetic_axis_r magnetic_axis_z x_point_r x_point_z elongation triangularity_lower triangularity_upper minor_radius q95 beta_pol beta_tor"
OUTPUTS = {
    "E01": "risk ttd_ms",
    "E02": EQ,
    "E03": EQ + " ip pf cs",
    "E04": "te ne pe",
    "E05": "ccbv te psi",
    "S02": "unstable mechanism deltaW mode",
    "S03": "deltaB_T xi_m Phi_res_T b_pen_T core_T edge_T edge_core",
    "S04": "psi u energy gamma_s_inv",
}


def encode(obj):
    return json.dumps(obj, allow_nan=False, separators=(",", ":"), ensure_ascii=False)


def _pack_dir(args):
    panel = getattr(args, "panel", "core")
    return args.data_dir if panel == "full" else args.data_dir / "panels" / panel


def _is_frozen_pack(root):
    return (root / "questions").is_dir() and (root / "private").is_dir()


def _inline_attachment(asset_root, payload, cache=None):
    if payload.get("task") != "S04" or "static_mesh" in payload or "attachment" not in payload:
        return payload
    ref = payload.pop("attachment")
    if (
        not isinstance(ref, dict)
        or not isinstance(ref.get("path"), str)
        or not isinstance(ref.get("sha256"), str)
    ):
        raise ValueError("Invalid S04 attachment metadata")
    root = asset_root.resolve()
    path = (root / ref["path"]).resolve()
    if not path.is_relative_to(root):
        raise ValueError("Invalid attachment path")
    key = str(path)
    if cache is not None and key in cache:
        digest, mesh = cache[key]
    else:
        data = path.read_bytes()
        digest = sha256(data).hexdigest()
        mesh = strict_json(data.decode("utf-8"))
        if cache is not None:
            cache[key] = (digest, mesh)
    if digest != ref["sha256"]:
        raise ValueError("Attachment SHA256 mismatch")
    payload["static_mesh"] = mesh
    return payload


def rows(args):
    records = {t: [] for t in args.tasks}
    pack = _pack_dir(args)
    frozen = _is_frozen_pack(pack)
    if frozen:
        for task in records:
            if args.edge_dir and task in ("E06", "E07"):
                continue
            q_path = pack / "questions" / f"{task}.jsonl"
            a_path = pack / "private" / f"{task}.jsonl"
            if not (q_path.is_file() and a_path.is_file()):
                continue
            seen = set()
            with q_path.open("rb") as qf, a_path.open("rb") as af:
                while True:
                    q_off = qf.tell()
                    a_off = af.tell()
                    ql = qf.readline()
                    al = af.readline()
                    if not ql and not al:
                        break
                    if not ql or not al:
                        raise ValueError("Mismatched frozen question/private line counts for " + task)
                    a = strict_json(al.decode("utf-8"))
                    if not isinstance(a, dict) or "id" not in a or "group" not in a:
                        raise ValueError("Malformed private row in " + task)
                    rid = a["id"]
                    if rid in seen:
                        raise ValueError("Duplicate case in " + task)
                    seen.add(rid)
                    records[task].append(
                        {
                            "task": task,
                            "id": rid,
                            "group": a["group"],
                            "variant": a.get("variant"),
                            "q_path": q_path,
                            "q_offset": q_off,
                            "a_path": a_path,
                            "a_offset": a_off,
                            "asset_root": args.data_dir,
                        }
                    )
    else:
        for prefix, filename in (("E0", "experimental"), ("S", "simulated")):
            if not any(t.startswith(prefix) and t not in ("E06", "E07") for t in records):
                continue
            manifest = args.data_dir / (filename + ".json")
            if not manifest.is_file():
                continue
            # Simulation manifests also contain evaluator-only diagnostics.
            for r in json.loads(manifest.read_bytes()):
                if r["task"] in records and r["task"] in OUTPUTS:
                    records[r["task"]].append(r)
    if args.edge_dir and set(records) & {"E06", "E07"}:

        def read(name):
            table = {}
            with (args.edge_dir / (name + ".jsonl")).open(encoding="utf-8") as stream:
                for line in stream:
                    row = strict_json(line)
                    key = row["task"], row["id"]
                    if key in table or key[0] not in ("E06", "E07"):
                        raise ValueError("Invalid or duplicate edge case")
                    table[key] = row
            return table

        questions, answers = read("questions"), read("answers")
        if questions.keys() != answers.keys():
            raise ValueError("Mismatched edge question/answer IDs")
        for (task, key), answer in answers.items():
            if task in records:
                records[task].append(dict(answer, signals=questions[task, key]["signals"]))
    for task, items in records.items():
        if len({r.get("file", r.get("id")) for r in items}) != len(items):
            raise ValueError("Duplicate case in " + task)
    return records


def step(n, k):
    return np.linspace(0, n - 1, min(k, n)).round().astype(int)


def numbers(a):
    if isinstance(a, list):
        return [numbers(x) for x in a]
    if isinstance(a, float):
        return float(format(a, ".7g")) if np.isfinite(a) else None
    if isinstance(a, complex):
        return [numbers(a.real), numbers(a.imag)]
    return a


def interior_nodes(rz, points):
    # Uniform strides through tear_circ_199 hit almost the same poloidal angle.
    # Place a sunflower pattern inside the circular plasma, using only geometry.
    j = np.arange(points)
    angle = j * np.pi * (3 - np.sqrt(5))
    radius = 0.92 * np.sqrt((j + 0.5) / points)
    xy = np.column_stack((radius * np.cos(angle), radius * np.sin(angle)))
    xy = (rz.min(axis=0) + rz.max(axis=0)) / 2 + xy * np.ptp(rz, axis=0) / 2
    nodes = np.argmin(np.sum((xy[:, None, :] - rz[None, :, :]) ** 2, axis=2), axis=1)
    if len(set(nodes)) != points:
        raise ValueError("Nonunique JOREK probes")
    return nodes


def observe(a, task, name, nodes):
    sizes = [min(n, 12) for n in a.shape]
    if task == "S04":
        sizes = [min(n, 16) for n in a.shape]
    elif task.startswith("S"):
        if a.ndim == 1:
            sizes = list(a.shape)
        elif name == "coil_xyz_m":
            sizes = [18, 8, 3]
    elif a.ndim == 2:
        sizes[1] = min(a.shape[1], 40 if a.shape[1] <= 40 else 16)
    elif a.ndim == 3:
        sizes = [4, 8, 8]
    elif task == "E01":
        sizes = [40]
    ix = [step(n, k) for n, k in zip(a.shape, sizes)]
    if task == "S04" and name in ("rz_m", "boundary", "eq", "psi", "u"):
        ix[0 if name in ("rz_m", "boundary") else -1] = nodes
    return {
        "shape": a.shape,
        "axes": [x.tolist() for x in ix],
        "values": numbers(a[np.ix_(*ix)].tolist() if ix else a.item()),
    }


def indices(a, task, name, mask, points, nodes):
    if task == "S04" and a.ndim == 3:
        return np.array([(i, j, k) for i in range(len(a)) for j in range(2) for k in nodes])
    if task == "S03" and a.ndim == 3:
        cells = np.argwhere(mask if mask is not None else np.ones(a.shape[:2], bool))
        return np.array([(i, j, c) for i, j in cells[step(len(cells), points)] for c in range(3)])
    if task == "E05":
        cells = np.argwhere(mask)
        return cells[step(len(cells), points)]
    if name in ("mode", "Phi_res_T", "b_pen_T", "energy") or a.size <= points:
        return np.argwhere(np.ones(a.shape, bool))
    # Cover each frame of a profile or field, with spatially distributed probes.
    if a.ndim > 1:
        space = np.prod(a.shape[1:])
        positions = (np.arange(min(points, space)) + 0.5) / min(points, space)
        flat = (positions * space).astype(int)
        if a.ndim == 3:
            flat = flat // a.shape[-1] * a.shape[-1] + (
                (np.arange(len(flat)) * 0.618 + 0.5) % 1 * a.shape[-1]
            ).astype(int)
        times = step(len(a), points) if name == "pf" else range(len(a))
        return np.array([(i, *np.unravel_index(k, a.shape[1:])) for i in times for k in flat])
    return step(len(a), points)[:, None]


def _read_jsonl_at(path, offset):
    with path.open("rb") as stream:
        stream.seek(offset)
        return strict_json(stream.readline().decode("utf-8"))


def build(root, r, points, *, asset_cache=None):
    task = r["task"]
    if "q_path" in r:
        q = _read_jsonl_at(r["q_path"], r["q_offset"])
        a = _read_jsonl_at(r["a_path"], r["a_offset"])
        if not isinstance(q, dict) or q.keys() != {"id", "system", "payload"}:
            raise ValueError("Invalid frozen question record for " + task)
        p = q["payload"]
        if (
            q["id"] != r["id"]
            or a["id"] != r["id"]
            or q["system"] != SYSTEM
            or not isinstance(p, dict)
            or p.get("task") != task
            or not isinstance(p.get("query"), dict)
            or not isinstance(a.get("target"), dict)
            or p["query"].keys() != a["target"].keys()
            or (_FORBIDDEN_PAYLOAD_KEYS & p.keys())
        ):
            raise ValueError("Invalid frozen question/answer contract for " + task)
        _inline_attachment(r["asset_root"], p, asset_cache)
        return p, a["target"]
    p = {"schema": SCHEMA, "task": task, "instruction": INSTRUCTIONS[task], "query": {}}
    q = p["query"]
    if task in ("E06", "E07"):
        q.update({"mode": ["L", "H"]} if task == "E06" else {"peaks_ms": "array of times"})
        signals = r["signals"]
        p.update(
            units=EDGE_UNITS,
            ms=signals["ms"],
            detail={n: signals["detail"][n] for n in "rmu"},
            overview={
                n: signals["overview"][n]
                for n in ("r", "m", "u", "ip", "ne", "w")
                if n in signals["overview"]
            },
        )
        return p, r["target"]
    path = (root / r["file"]).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError("Invalid NPZ path")
    with np.load(path, allow_pickle=False) as f:
        data = dict(f)
    meta = {}
    nodes = None
    if task.startswith("E"):
        base = root / "metadata" / str(int(r["shot"]))
        meta = json.loads(base.with_suffix(".json").read_bytes())
        p.update(variant=r["variant"], clock="ms relative to window cutoff", coordinates={})
        axes = {
            axis
            for key in data
            if key.startswith(("x__", "y__", "a__"))
            for axis in meta.get(key[3:], {}).get("axes", [])
        }
        with np.load(base.with_suffix(".npz"), allow_pickle=False) as coords:
            for key in coords:
                if key in axes or (
                    task in ("E02", "E03")
                    and key.startswith("magnetics__")
                    and key.endswith(("_r", "_z", "_phi_1", "_phi_2", "_length"))
                ):
                    p["coordinates"][key] = numbers(coords[key].tolist())
    elif task == "S04":
        nodes = interior_nodes(data["x__rz_m"], points)
        p.update(history_s=data["tx__time_s"].tolist(), forecast_s=data["ty__time_s"].tolist())
    else:
        p["grid"] = "psi_Wb_rad on Z_m,R_m. Profiles on psi_n. lcfs_RZ_m columns R,Z."

    def annotate(item, name, key, ix):
        if task.startswith("E") and name not in meta and name != "risk":
            raise ValueError("Missing signal metadata for " + name)
        if name in meta:
            m = meta[name]
            item.update(unit=m["unit"], dimensions=m["axes"])
            times = 1000 * data["t" + key] - r["cut_ms"]
            if not np.isfinite(times).all() or (key.startswith("x__") and np.any(times >= 0)):
                raise ValueError("Invalid observation clock for " + name)
            item["ms"] = numbers(times[ix].tolist())

    for key, a in data.items():
        if key.startswith(("x__", "a__")):
            name = key[3:]
            if key.startswith("a__") and task not in ("E03", "E04"):
                raise ValueError("Unexpected replay")
            item = observe(a, task, name, nodes)
            annotate(item, name, key, item["axes"][0] if a.ndim else [])
            p.setdefault("observations" if key[0] == "x" else "replay", {})[name] = item
    targets = {}
    fields = "ti vi" if task == "E04" and r["variant"] == "ion" else OUTPUTS[task]
    if task == "E05":
        fields = " ".join(n for n in ["ccbv", "flux", "sxr", "da", "te", "ne", "psi"] if "mask__" + n in data)
        if len(fields.split()) != 3:
            raise ValueError("Expected three masked fields")
    if task == "E01":
        p["horizon_ms"] = data["horizon_ms"].tolist()
    for name in fields.split():
        a = data["y__" + name]
        if not a.ndim:
            q[name] = {
                "unstable": [0, 1],
                "mechanism": ["stable", "internal", "free_boundary"],
                "ttd_ms": "number in (0,100]",
            }.get(name, "number")
            targets[name] = a.item() if a.dtype.kind in "US" or np.isfinite(a) else None
            continue
        ix = indices(a, task, name, data.get("mask__" + name), points, nodes)
        if not len(ix):
            continue
        values = a[tuple(ix.T)]
        q[name] = {"shape": a.shape, "indices": ix.tolist(), "complex": bool(np.iscomplexobj(a))}
        annotate(q[name], name, "y__" + name, ix[:, 0])
        targets[name] = [[x.real, x.imag] if np.iscomplexobj(a) else x for x in values.tolist()]
        targets[name] = [v if ok else None for v, ok in zip(targets[name], np.isfinite(values))]
        if task == "E05":
            x = data["x__" + name]
            if np.isfinite(x[tuple(ix.T)]).any():
                raise ValueError("Unmasked completion target")
            q[name]["observed_neighbors"] = [
                [
                    numbers(x[tuple(row + sign * axis)].item())
                    if np.all((row + sign * axis >= 0) & (row + sign * axis < x.shape))
                    else None
                    for axis in np.eye(x.ndim, dtype=int)
                    for sign in (-1, 1)
                ]
                for row in ix
            ]
            q[name]["neighbor_order"] = "minus one and plus one on each successive axis"
    return p, targets


def select(records, seed, limit):
    for task, rows_ in records.items():

        def sort_key(r, task=task):
            return sha256(encode([seed, task, r.get("file", r.get("id"))]).encode()).digest()

        yield from sorted(rows_, key=sort_key)[:limit]
