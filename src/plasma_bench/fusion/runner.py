"""Frozen, serial single-decision suites using FUABench's metered provider."""

from argparse import Namespace
from collections import Counter, defaultdict
from contextlib import contextmanager
from hashlib import sha256
from itertools import combinations

from .. import reasoning_chat_provider as paired
from ..metering import Metered
from ..paths import git_commit
from ..protocol import strict_json
from ..providers import ProviderError
from ..records import now as _now
from ..records import runtime_digest as _runtime_digest
from ..records import write_json as _write
from . import SCHEMA
from .cases import SYSTEM, build, encode, rows, select
from .metrics import aggregate, decode, number


def read(path):
    return strict_json(path.read_text(encoding="utf-8"))


def digest(obj):
    return sha256(encode(obj).encode()).hexdigest()


def check(args):
    for items in (args.models, args.tasks, args.efforts, args.seeds):
        if len(set(items)) != len(items):
            raise ValueError("Repeated suite selection")
    for model in args.models:
        paired.model_id(model)
    if (
        not 4 <= args.points <= 32
        or args.replicates < 1
        or not 0 <= args.api_retries <= 10
        or not 0 < args.timeout_s <= 3600
        or (args.limit_per_task is not None and args.limit_per_task < 1)
    ):
        raise ValueError("Check points (4..32), replicates, retries, timeout and limits")
    if args.resume and not args.execute:
        raise ValueError("Resume requires explicit execution")
    if args.export_dir and args.execute:
        raise ValueError("Use export offline")
    if args.output_dir and not args.execute:
        raise ValueError("Use --export-dir for offline files")
    if args.execute and (not args.output_dir or not args.base_url):
        raise ValueError("Execution requires a study output directory and API root")


def _load_item(entry, expected_sha256, asset_cache):
    kind, data, target = entry
    if kind == "frozen":
        prompt, current = build(data["asset_root"], data, 0, asset_cache=asset_cache)
        if digest(current) != digest(target):
            raise ValueError("Target changed since plan freeze")
    else:
        prompt = strict_json(data)
    if digest([SYSTEM, prompt]) != expected_sha256:
        raise ValueError("Input changed since plan freeze for " + prompt["task"])
    return prompt, target


def freeze(args):
    check(args)
    data = rows(args)
    scales = read(args.scales) if args.scales else {}
    if not isinstance(scales, dict) or any(not number(x) or x <= 0 for x in scales.values()):
        raise ValueError("Expected a mapping of field to positive training RMS")
    asset_cache = {}
    bank, cases, jobs = {}, [], []
    for seed in args.seeds:
        for r in select(data, seed, args.limit_per_task):
            task = r["task"]
            key = task, r.get("file", r.get("id"))
            if key not in bank:
                try:
                    prompt, target = build(args.data_dir, r, args.points, asset_cache=asset_cache)
                    if task in ("E06", "E07"):
                        decode(encode(target), prompt)
                    input_sha = digest([SYSTEM, prompt])
                    target_sha = digest(target)
                except (KeyError, IndexError, TypeError) as exc:
                    raise ValueError(f"Malformed {task} source") from exc
                if "q_path" in r:
                    bank[key] = (("frozen", r, target), input_sha, target_sha)
                else:
                    bank[key] = (("inline", encode(prompt), target), input_sha, target_sha)
            _, input_sha, target_sha = bank[key]
            group = r.get("shot", r.get("family", r.get("group")))
            case = {
                "task": task,
                "seed": seed,
                "id": digest(key),
                "group": group,
                "variant": r.get("variant"),
                "input_sha256": input_sha,
                "target_sha256": target_sha,
            }
            if "q_path" in r:
                # The standalone scorer uses the original panel ID. Keep it off the model wire.
                case["panel_id"] = r["id"]
            cases.append(case)
            for rep in range(args.replicates):
                for effort in args.efforts:
                    models = args.models if (len(cases) + rep) % 2 else args.models[::-1]
                    for model in models:
                        jobs.append(
                            {"case": len(cases) - 1, "model": model, "effort": effort, "replicate": rep}
                        )
    pending = [t for t, rs in data.items() if not rs]
    plan = {
        "task_schema": SCHEMA,
        "track": "direct-probes",
        "panel": getattr(args, "panel", "core"),
        "points": args.points,
        "concurrency": 1,
        "tasks": list(args.tasks),
        "models": list(args.models),
        "efforts": list(args.efforts),
        "wire_protocols": {e: paired.NONSTREAMING.get(e, paired.PROTOCOL) for e in args.efforts},
        "max_tokens_by_effort": {
            e: None if e in paired.NONSTREAMING else paired.MAX_TOKENS for e in args.efforts
        },
        "seeds": list(args.seeds),
        "replicates": args.replicates,
        "api_retries": args.api_retries,
        "timeout_s": args.timeout_s,
        "pending": pending,
        "cases_by_task": dict(Counter(c["task"] for c in cases)),
        "cases": len(cases),
        "decisions": len(jobs),
        "max_requests": len(jobs) * (1 + args.api_retries),
        "scales": scales,
        "runtime_sha256": _runtime_digest(),
        "git_commit": git_commit(),
        "roster_sha256": digest([cases, jobs]),
    }
    if args.execute:
        if pending or not jobs:
            raise ValueError("No eligible cases for " + ",".join(pending))
        if args.max_requests is None or args.max_requests < plan["max_requests"]:
            raise ValueError(f"Explicit --max-requests must cover {plan['max_requests']} attempts")
        plan["api_root_sha256"] = sha256(args.base_url.rstrip("/").encode()).hexdigest()
    lookup = {digest(k): v[0] for k, v in bank.items()}
    return plan, cases, jobs, lookup


def export(root, plan, cases, bank):
    root.mkdir(parents=True, exist_ok=False)
    _write(root / "plan.json", plan)
    asset_cache = {}
    with (
        (root / "questions.jsonl").open("x", encoding="utf-8") as q,
        (root / "private-answers.jsonl").open("x", encoding="utf-8") as a,
    ):
        for i, case in enumerate(cases):
            payload, target = _load_item(bank[case["id"]], case["input_sha256"], asset_cache)
            q.write(encode({"index": i, "system": SYSTEM, "payload": payload}) + "\n")
            a.write(encode({"index": i, "case": case, "target": target}) + "\n")


@contextmanager
def exclusive(root):
    lock = root / ".fusion-lock"
    try:
        lock.mkdir()
    except FileExistsError:
        raise RuntimeError(
            "Study locked. Verify the previous process stopped before clearing the lock."
        ) from None
    try:
        yield
    finally:
        lock.rmdir()


def completed(root, study):
    results = []
    attempts = 0
    gap = False
    for i, job in enumerate(study["jobs"]):
        path = root / "runs" / f"{i:06d}"
        if not path.exists():
            gap = True
            continue
        if gap or not (path / "summary.json").is_file():
            raise ValueError("Noncontiguous or interrupted run. Will not replay an ambiguous request.")
        result = read(path / "summary.json")
        case = study["roster"][job["case"]]
        requests = [
            strict_json(line) for line in (path / "requests.jsonl").read_text(encoding="utf-8").splitlines()
        ]
        if (
            result["job"] != job
            or digest(result["target"]) != case["target_sha256"]
            or not 1 <= len(requests) <= 1 + study["api_retries"]
            or any(r["input_sha256"] != case["input_sha256"] for r in requests)
            or result["attempts"] != len(requests)
            or result["group"] != case["group"]
        ):
            raise ValueError("Invalid run journal")
        attempts += len(requests)
        results.append(result)
    return results, attempts


def analyze(root, study, results, attempts):
    groups = defaultdict(lambda: defaultdict(dict))
    status = Counter()
    for row in results:
        j = row["job"]
        case = study["roster"][j["case"]]
        key = case["task"], j["effort"], case["seed"], j["replicate"]
        groups[key][j["model"]][j["case"]] = row
        status[row["status"]] += 1
    scores, pairs = [], []
    for (task, effort, seed, rep), tables in groups.items():
        cond = {"task": task, "effort": effort, "seed": seed, "replicate": rep}
        valid = {}
        for model in study["models"]:
            table = tables.get(model, {})
            good = valid[model] = {i: r for i, r in table.items() if r["status"] == "valid"}
            variants = defaultdict(list)
            if task in ("E04", "E05"):
                for i, r in good.items():
                    variants[study["roster"][i]["variant"]].append(r)
            scores.append(
                dict(
                    **cond,
                    model=model,
                    completed=len(table),
                    valid=len(good),
                    valid_fraction=len(good) / len(table) if table else None,
                    variants={
                        name: aggregate(task, subset, study["scales"], variant=name)
                        for name, subset in variants.items()
                    },
                    **aggregate(task, list(good.values()), study["scales"]),
                )
            )
        for a, b in combinations(valid, 2):
            shared = sorted(valid[a].keys() & valid[b].keys())
            left, right = [aggregate(task, [valid[m][i] for i in shared], study["scales"]) for m in (a, b)]
            x, y = left["score"], right["score"]
            rmse = {
                k: left["rmse"][k] - right["rmse"][k]
                for k in left.get("rmse", {})
                if k in right.get("rmse", {})
            }
            pairs.append(
                dict(
                    **cond,
                    models=[a, b],
                    valid_pairs=len(shared),
                    metric=left["metric"],
                    scores=[x, y],
                    delta_a_minus_b=x - y if None not in (x, y) else None,
                    field_rmse_delta_a_minus_b=rmse,
                )
            )
    out = {
        "task_schema": SCHEMA,
        "track": study["track"],
        "decisions": study["decisions"],
        "completed": len(results),
        "attempts": attempts,
        "status": dict(status),
        "by_condition": scores,
        "paired": pairs,
    }
    _write(root / "analysis.json", out)
    return out


def rebuild(root):
    with exclusive(root):
        study = read(root / "study.json")
        if study["task_schema"] != SCHEMA or study["roster_sha256"] != digest(
            [study["roster"], study["jobs"]]
        ):
            raise ValueError("Invalid fusion study")
        return analyze(root, study, *completed(root, study))


def run(args):
    from ..cli import _provider

    plan, cases, jobs, bank = freeze(args)
    if not args.execute:
        if args.export_dir:
            export(args.export_dir, plan, cases, bank)
        return dict(
            plan,
            mode="offline_export" if args.export_dir else "plan_only",
            **({} if args.brief else {"roster": cases, "jobs": jobs}),
        )
    clients = {
        (m, e): _provider(
            Namespace(**vars(args), provider=paired.PAIRED_PROVIDER, model=m, reasoning_effort=e)
        )
        for m in args.models
        for e in args.efforts
    }
    root = args.output_dir
    study = dict(plan, roster=cases, jobs=jobs)
    if not args.resume:
        root.mkdir(parents=True, exist_ok=False)
    with exclusive(root):
        if args.resume:
            if read(root / "study.json") != study:
                raise ValueError("Study selection, data, endpoint or code changed")
            results, attempts = completed(root, study)
        else:
            _write(root / "study.json", study)
            results, attempts = [], 0

        def guard():
            nonlocal attempts
            if attempts >= plan["max_requests"]:
                raise RuntimeError("Attempt budget exhausted")
            attempts += 1

        asset_cache = {}
        for i, job in enumerate(jobs[len(results) :], start=len(results)):
            case = cases[job["case"]]
            payload, target = _load_item(bank[case["id"]], case["input_sha256"], asset_cache)
            path = root / "runs" / f"{i:06d}"
            path.mkdir(parents=True, exist_ok=False)
            meter = Metered(
                clients[job["model"], job["effort"]],
                path,
                api_retries=args.api_retries,
                before_attempt=guard,
            )
            prediction = None
            try:
                reply = meter.complete(system=SYSTEM, payload=payload)
            except (TimeoutError, ProviderError):
                status = "transport_failed"
            else:
                try:
                    prediction = decode(reply.text, payload)
                    status = "valid"
                except ValueError:
                    status = "invalid"
            decision = {"status": status, "prediction": prediction}
            (path / "decisions.jsonl").write_text(encode(decision) + "\n", encoding="utf-8")
            result = dict(job=job, group=case["group"], target=target, attempts=meter.attempts, **decision)
            _write(path / "summary.json", result)
            results.append(result)
            _write(root / "progress.json", {"completed": i + 1, "attempts": attempts, "updated_at": _now()})
            if status == "transport_failed":
                break
        out = analyze(root, study, results, attempts)
        if results and results[-1]["status"] == "transport_failed":
            raise RuntimeError("Transport failed. See analysis.json. Resume skips this recorded failure.")
        return {k: v for k, v in out.items() if k not in ("by_condition", "paired")} if args.brief else out


def submission(root, output, *, model=None, effort=None, seed=None, replicate=None):
    """Turn one saved model condition into the bundled scorer's JSONL format."""
    with exclusive(root):
        study = read(root / "study.json")
        if (
            study.get("task_schema") != SCHEMA
            or digest([study["roster"], study["jobs"]]) != study["roster_sha256"]
        ):
            raise ValueError("Invalid fusion study")
        results, _ = completed(root, study)
        if len(results) != len(study["jobs"]):
            raise ValueError("Submission requires a completed study")
        selected = []
        identifiers = set()
        conditions = set()
        for record in results:
            job = record["job"]
            case = study["roster"][job["case"]]
            condition = (job["model"], job["effort"], case["seed"], job["replicate"])
            requested = (model, effort, seed, replicate)
            if any(want is not None and want != actual for want, actual in zip(requested, condition)):
                continue
            conditions.add(condition)
            uid = case.get("panel_id")
            if not uid:
                raise ValueError("Use a frozen panel to create a scorer submission")
            if uid in identifiers:
                raise ValueError("Choose one --model, --effort, --seed and --replicate")
            identifiers.add(uid)
            if record["status"] == "valid":
                selected.append({"id": uid, "response": encode(record["prediction"])})
        if len(conditions) != 1:
            raise ValueError("Choose exactly one model, effort, seed and replicate")
        with output.open("x", encoding="utf-8") as stream:
            for row in selected:
                stream.write(encode(row) + "\n")
    return dict(
        panel=study["panel"],
        cases=len(identifiers),
        exported=len(selected),
        missing=len(identifiers) - len(selected),
    )
