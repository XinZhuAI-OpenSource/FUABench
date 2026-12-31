"""One isolated simulator and one fresh client process per control episode."""

import json
import sys
from contextlib import ExitStack, closing
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

import numpy as np

from plasma_bench import prompts, ramp
from plasma_bench.hfm import controller, plan
from plasma_bench.hfm.client import HFM
from plasma_bench.hfm.journal import Journal
from plasma_bench.hfm.service import DEFAULT_IMAGE
from plasma_bench.paths import git_commit
from plasma_bench.providers import Completion, ProviderError
from plasma_bench.ramp import controller as ramp_controller
from plasma_bench.records import now, runtime_digest, write_json

from .prompts import render
from .resources import isolated_service
from .study import TASK_SCHEMA, describe


class _BoundaryRecorder:
    """Tee full-resolution LCFS into a private sidecar before the policy projection."""

    def __init__(self, connection, directory):
        self.inner = connection
        self.path = directory / "geometry.jsonl"
        self.index = 0

    def __getattr__(self, key):
        return getattr(self.inner, key)

    def reset(self):
        self.index = 0
        return self._record(self.inner.reset())

    def step(self, volts):
        self.index += 1
        return self._record(self.inner.step(volts))

    def _record(self, raw):
        if not raw.get("is_failure", False):
            try:
                rz = np.asarray([raw["rB"], raw["zB"]], dtype=float).reshape(2, 32)
            except (KeyError, TypeError, ValueError):
                return raw
            if np.isfinite(rz).all():
                with self.path.open("a", encoding="utf-8") as out:
                    out.write(
                        json.dumps(
                            dict(step=self.index, lcfs_r=rz[0].tolist(), lcfs_z=rz[1].tolist()),
                            allow_nan=False,
                        )
                        + "\n"
                    )
        return raw


def evaluate(case, provider, journal, port):
    """Pass only measured observations and public instructions to the client."""
    if case.task == "T4":

        def factory(c):
            env = ramp.RampEnv(c, port=port)
            env.conn = _BoundaryRecorder(env.conn, journal.path)
            return env

        try:
            ramp_controller.Session([case], journal, factory).run(provider)
        except ProviderError:
            # The ramp loop journals model failures before propagating them.
            if not journal.cases or journal.cases[-1]["status"] != "model_error":
                raise
    else:

        def factory(c):
            env = HFM(
                port=port,
                shot=c.shot,
                seed=c.seed,
                pid_z=c.pid_z,
                max_steps=c.max_steps,
                task=c.task,
                profile=c.profile,
            )
            env._engine = _BoundaryRecorder(env._engine, journal.path)
            return env

        with closing(controller.Session([case], journal, factory)) as session:
            session.advance()
            while session.status == "ready":
                session.ask(provider)
            if session.error:
                raise session.error

    (result,) = journal.cases
    if result["status"] == "simulator_error":
        raise RuntimeError("Simulator failed. Review the local episode journal")
    return result


def _run_case(case, directory, *, episode=None, timeout=None):
    """Launch the client on the first ready frame, after the simulator has reset."""
    session_id = uuid4().hex
    directory.mkdir(mode=0o700, parents=True, exist_ok=False)
    system = prompts.instructions(case)
    manifest = dict(
        session_id=session_id,
        task_schema=TASK_SCHEMA,
        synthetic=episode is None,
        plan=(ramp if case.task == "T4" else plan).describe([case]),
        clock="synchronous",
        image=DEFAULT_IMAGE,
        git_commit=git_commit(),
        code_sha256=runtime_digest(),
        system=system,
        prompt_version=prompts.VERSION,
        system_sha256=sha256(system.encode()).hexdigest(),
        timeout_s=timeout,
        versions={"python": sys.version.split()[0], "numpy": np.__version__},
    )
    if episode is not None:
        manifest.update(episode.describe())
        (directory / "prompt.txt").write_text(render(case), encoding="utf-8")
    journal = Journal(directory / "runs", manifest)
    with closing(journal), isolated_service(DEFAULT_IMAGE, directory=directory) as port, ExitStack() as stack:
        if episode is None:
            provider = _SimulatorCheck()
        else:
            from .bridge import Bridge
            from .clients import launch

            def start():
                return stack.enter_context(launch(episode, session_id, directory))

            provider = Bridge(case, directory, session_id, timeout, start)
        try:
            result = evaluate(case, provider, journal, port)
        except BaseException:
            if episode is not None:
                provider.abort()
            raise
        if episode is not None:
            provider.finish(result)
    return {key: result[key] for key in ("task", "shot", "steps", "decisions", "status", "reason")}


class _SimulatorCheck:
    """A smoke fixture used exclusively by the model-free check command."""

    def complete(self, *, system, payload):
        return Completion(json.dumps({"volts_V": [[0] * 7] * payload["horizon"]}))


def check(case, directory):
    if not 1 <= case.max_steps <= 10:
        raise ValueError("Simulator checks are limited to ten steps")
    result = _run_case(case, directory)
    if result["status"] != "completed" or result["steps"] != case.max_steps:
        raise RuntimeError("The simulator stopped during the check")
    return dict(synthetic=True, **result)


def run(episodes, directory: Path, *, timeout):
    from .clients import doctor

    for client, effort in sorted({(ep.client, ep.effort) for ep in episodes}):
        doctor(client, effort, require_access=True)
    directory.mkdir(mode=0o700, parents=True, exist_ok=False)
    study = describe(episodes)
    write_json(directory / "study.json", dict(study, started_at=now(), timeout_s=timeout))
    results = []
    for index, episode in enumerate(episodes, 1):
        name = f"{index:04d}-{episode.client}-{episode.case.case_id}"
        print(f"[{index}/{len(episodes)}] {name}", file=sys.stderr, flush=True)
        result = _run_case(episode.case, directory / name, episode=episode, timeout=timeout)
        results.append(dict(directory=name, **result))
        write_json(directory / "progress.json", dict(updated_at=now(), results=results))
        if result["status"] == "model_error" and result["reason"] not in {"invalid_reply", "token_limit"}:
            raise RuntimeError(f"Client stopped ({result['reason']}). Preserved the partial episode")
    return dict(episodes=len(results), results=results)
