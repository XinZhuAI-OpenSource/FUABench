"""Recompute tracking time from private truth frames without contacting a simulator."""

import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import fmean

from plasma_bench.hfm import controller, tasks
from plasma_bench.hfm.service import DEFAULT_IMAGE
from plasma_bench.prompts import instructions
from plasma_bench.protocol import strict_json
from plasma_bench.ramp import environment, scoring

from .bridge import fingerprint
from .prompts import digest, render
from .study import EQUILIBRIUM_TIME_MS, INITIAL_BY_SHOT, LEGACY_SEEDS, SEED_SETS, TASK_SCHEMA, Episode, build_case


def _read(path):
    return strict_json(path.read_text(encoding="utf-8"))


def _lines(path):
    if not path.is_file():
        return []
    with path.open(encoding="utf-8") as stream:
        return [strict_json(line) for line in stream]


def _verify_frames(case, frames, status):
    """RESET can establish safety. Only post-action samples earn tracking time."""
    if not 1 <= len(frames) <= case.max_steps + 1:
        raise ValueError("Missing reset or extra steps")
    scores = []
    for index, frame in enumerate(frames):
        if (
            frame["case_id"] != case.case_id
            or frame["step"] != index
            or frame["time_ms"] != getattr(case, "start_time_ms", 0) + index
            or (index == 0 and (frame["decision_index"] or frame["request_V"] is not None))
        ):
            raise ValueError("Inconsistent frame identity, time or reset")
        if case.task == "T4":
            target = case.reference(index)
            if frame["target"] != target:
                raise ValueError("Incorrect ramp reference")
            score = scoring.evaluate(frame["truth"], target)
        else:
            score = tasks.evaluate(case.task, frame["truth"], shot=case.shot, radial=case.radial)
        if frame["score"] != score:
            raise ValueError("Recorded score disagrees with simulation truth")
        scores.append(score)
    if case.task == "T4":
        return scoring.summarize(scores[0], scores[1:], case.max_steps, start_time_ms=case.start_time_ms)
    return tasks.summarize(
        case.task, scores[1:], planned_steps=case.max_steps, status=status, initial=scores[0]
    )


def _verify_decisions(case, frames, decisions, result, events):
    if len(decisions) != result["decisions"] or len(decisions) > case.describe()["max_decisions"]:
        raise ValueError("Unexpected decision count")
    validate = environment.validate if case.task == "T4" else controller.validate
    applied = 0
    ready = [event for event in events if event["event"] == "ready"]
    submitted = [event for event in events if event["event"] == "submitted"]
    if events and (len(ready) != len(decisions) or len(submitted) != sum("raw" in d for d in decisions)):
        raise ValueError("Client events and decisions disagree")
    for index, decision in enumerate(decisions, 1):
        request = decision["request"]
        if (
            decision["case_id"] != case.case_id
            or decision["decision_index"] != index
            or request["step"] != applied
            or request["task"] != case.task
            or request["strategy"] != case.strategy
        ):
            raise ValueError("Inconsistent decision order or identity")
        if events:
            key = fingerprint(instructions(case), request)
            if ready[index - 1]["input_sha256"] != key:
                raise ValueError("Public observation changed")
            if "raw" in decision and (
                submitted[index - 1]["reply_sha256"] != digest(decision["raw"])
                or submitted[index - 1]["input_sha256"] != key
            ):
                raise ValueError("Client submission changed")
        if "error" in decision:
            if index != len(decisions) or result["status"] != "model_error":
                raise ValueError("Nonterminal client error")
            continue
        block = validate(decision["volts_V"], case.horizon)
        if strict_json(decision["raw"]) != {"volts_V": block}:
            raise ValueError("Submission and accepted block disagree")
        for row in block:
            for _ in range(case.repeat):
                if applied == len(frames) - 1:
                    if index != len(decisions) or result["status"] not in {"completed", "physical_failure"}:
                        raise ValueError("Truncated action block")
                    break
                applied += 1
                if frames[applied]["decision_index"] != index or frames[applied]["request_V"] != row:
                    raise ValueError("Applied voltage differs from the submitted schedule")
    if applied != result["steps"] or applied != len(frames) - 1:
        raise ValueError("Step count differs from the trajectory")


def _client_metrics(folder, manifest, events, result):
    """Check saved client identity and retain missing usage as unknown."""
    client = _read(folder / "client.json")
    if (
        client["session_id"] != manifest["session_id"]
        or client["client"] != manifest["client"]
        or client["version"] != manifest["client_version"]
    ):
        raise ValueError("Client metadata disagrees with the episode")
    submitted = [event for event in events if event["event"] == "submitted"]
    requests = _lines(folder / "api-usage.jsonl")
    if result["reason"] == "token_limit":
        last = requests[-1] if requests else {}
        cutoff = events[-2] if len(events) > 1 else {}
        if (
            manifest["client"] != "deepseek-harness"
            or result["status"] != "model_error"
            or client["error"] != "token_limit"
            or last.get("error") != "token_limit"
            or last.get("finished") is not False
            or last.get("stop_reason") != "max_tokens"
            or last.get("request_index") != len(requests)
            or cutoff.get("event") != "token_limit"
            or cutoff.get("step") != result["steps"]
            or cutoff.get("request_index") != len(requests)
            or len(submitted) + 1 != result["decisions"]
        ):
            raise ValueError("Unconfirmed output token cutoff")
    if manifest["client"] == "deepseek-harness":
        if client["requests"] != len(requests) or any(
            row["request_index"] != i
            or row["model"] != manifest["model"]
            or row["effort"] != manifest["effort"]
            for i, row in enumerate(requests, 1)
        ):
            raise ValueError("Inconsistent Messages request metadata")
        counts = [row["usage"] for row in requests]
    else:
        counts = [client.get("usage", {})]
    usage = {}
    for name in (
        "input_tokens",
        "output_tokens",
        "reasoning_tokens",
        "reasoning_output_tokens",
        "cache_read_input_tokens",
        "cache_creation_input_tokens",
        "cached_input_tokens",
    ):
        if counts and all(name in row for row in counts):
            if any(type(row[name]) is not int or row[name] < 0 for row in counts):
                raise ValueError("Invalid usage counter")
            usage[name] = sum(row[name] for row in counts)
    return dict(
        submissions=len(submitted),
        usage=usage or None,
        client_error=client["error"],
        final_timeout=client["final_timeout"],
        exit_code=client["exit_code"],
    )


def verify(folder: Path):
    paths = list((folder / "runs").glob("*/manifest.json"))
    if len(paths) != 1:
        raise ValueError("Expected one evaluator journal per episode")
    run = paths[0].parent
    manifest = _read(paths[0])
    if manifest.get("task_schema") != TASK_SCHEMA or manifest["image"] != DEFAULT_IMAGE:
        raise ValueError("Unexpected control schema or simulator")
    summary = _read(run / "summary.json")
    if not summary["closed"] or len(summary["cases"]) != 1:
        raise ValueError("Unfinished episode")
    (result,) = summary["cases"]
    (saved,) = manifest["plan"]["cases"]
    seed_set = next((key for key, row in SEED_SETS.items() if row.get(saved["shot"]) == saved["seed"]), None)
    case = build_case(
        saved["task"],
        saved["shot"],
        seed_set=seed_set,
        steps=saved["max_steps"],
        strategy=saved["strategy"],
        profile=saved["profile"],
    )
    if (
        saved != strict_json(json.dumps(case.describe(), allow_nan=False))
        or any(result[key] != value for key, value in saved.items())
        or manifest["system"] != instructions(case)
        or manifest["system_sha256"] != digest(instructions(case))
    ):
        raise ValueError("Case or observation instructions changed")
    synthetic = manifest["synthetic"]
    initial = INITIAL_BY_SHOT[case.shot]
    snapshot = EQUILIBRIUM_TIME_MS[initial]
    if manifest.get("equilibrium_time_ms", snapshot) != snapshot:
        raise ValueError("Incorrect equilibrium time for the EXL-50U discharge")
    events = []
    counters = {}
    if not synthetic:
        expected = Episode(manifest["client"], manifest["effort"], seed_set, case).describe()
        # Earlier archives predate the discharge timestamp. Recover it from
        # the verified shot rather than treating it as elapsed control time.
        if "equilibrium_time_ms" not in manifest:
            expected.pop("equilibrium_time_ms")
        # Old journals stored only the shot and the original name of the seed set.
        # Check both against the independently recovered shot and numerical seed.
        if "initial_equilibrium" not in manifest and manifest.get("seed_set") in LEGACY_SEEDS:
            expected.pop("initial_equilibrium")
            if LEGACY_SEEDS[manifest["seed_set"]] == seed_set:
                expected["seed_set"] = manifest["seed_set"]
        if any(manifest.get(key) != value for key, value in expected.items()):
            raise ValueError("Experiment settings changed")
        if (folder / "prompt.txt").read_text(encoding="utf-8") != render(case):
            raise ValueError("Opening instructions changed")
        events = _lines(folder / "events.jsonl")
        if (
            not events
            or events[-1].get("reason") != result["reason"]
            or events[-1]["step"] != result["steps"]
        ):
            raise ValueError("Incomplete event history")
        counters = _client_metrics(folder, manifest, events, result)
    if result["status"] == "completed" and result["steps"] != case.max_steps:
        raise ValueError("Incomplete trajectory marked as completed")
    frames = _lines(run / "steps.jsonl")
    metrics = _verify_frames(case, frames, result["status"])
    if any(result[key] != value for key, value in metrics.items()):
        raise ValueError("Summary disagrees with recomputed tracking metrics")
    _verify_decisions(case, frames, _lines(run / "decisions.jsonl"), result, events)
    full = case.max_steps == case.spec()["full_steps"]
    label = "simulator_check" if synthetic else ("full" if full else "short")
    if label == "full" and not manifest["registered"]:
        label = "custom"
    return dict(
        run_id=manifest["run_id"],
        kind=label,
        initial_equilibrium=initial,
        equilibrium_time_ms=snapshot,
        seed_set=seed_set,
        client=manifest.get("client"),
        model=manifest.get("model"),
        effort=manifest.get("effort"),
        **{
            k: result[k]
            for k in (
                "task",
                "shot",
                "seed",
                "profile",
                "strategy",
                "max_steps",
                "status",
                "reason",
                "steps",
                "decisions",
            )
        },
        **counters,
        **metrics,
    )


def report(roots, *, brief=False):
    """Report all included episodes, retaining the planned denominator for early stops."""
    rows = []
    seen = set()
    for root in roots:
        for path in sorted(root.rglob("runs/*/manifest.json")):
            try:
                row = verify(path.parents[2])
            except (KeyError, IndexError, TypeError, ValueError) as exc:
                raise ValueError(f"Invalid control journal in {path.parents[2].name}. {exc}") from None
            if row["run_id"] in seen:
                raise ValueError("Duplicate episode in report inputs")
            seen.add(row["run_id"])
            rows.append(row)
    if not rows:
        raise ValueError("No control journals found")
    groups = defaultdict(list)
    keys = ("client", "model", "effort", "strategy", "profile", "task")
    for row in rows:
        if (
            row["kind"] == "full"
            and row.get("client_error") not in {"unexpected_tool_command", "unexpected_tool"}
            and (
                row["status"] in {"completed", "physical_failure"}
                or row["reason"] in {"token_limit", "invalid_reply"}
            )
        ):
            groups[tuple(row[k] for k in keys)].append(row["in_band_fraction"])
    out = dict(
        task_schema=TASK_SCHEMA,
        verified=len(rows),
        by_kind=dict(Counter(row["kind"] for row in rows)),
        by_reason=dict(Counter(row["reason"] for row in rows)),
        included=sum(len(v) for v in groups.values()),
        by_condition=[
            dict(zip(keys, key), episodes=len(vals), mean_in_band_fraction=fmean(vals))
            for key, vals in sorted(groups.items())
        ],
    )
    if not brief:
        out["episodes"] = rows
    return out
