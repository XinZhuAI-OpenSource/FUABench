"""File exchange between one network-isolated client and its private evaluator."""

import json
import os
import re
import secrets
import stat
from pathlib import Path
from time import monotonic, sleep

from plasma_bench.protocol import strict_json
from plasma_bench.providers import Completion, ProviderError
from plasma_bench.records import now, write_json

from .prompts import digest


def read_request(path):
    """Read one bounded list of literal arguments. Nothing received here is executed."""
    if not re.fullmatch(r"[0-9a-f]{24}\.request", path.name):
        raise ValueError("Invalid request name")
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    with os.fdopen(os.open(path, flags), "rb") as stream:
        st = os.fstat(stream.fileno())
        if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_size > 131072:
            raise ValueError("Invalid request file")
        args = strict_json(stream.read(131073).decode("utf-8"))
    if not (
        isinstance(args, list)
        and all(isinstance(arg, str) and "\0" not in arg for arg in args)
        and (
            args == ["observe"]
            or (len(args) == 3 and args[0] == "submit" and re.fullmatch("[0-9a-f]{32}", args[1]))
        )
    ):
        raise ValueError("Invalid client command")
    path.unlink()
    return args


def respond(path, state, *, error=False):
    """Use an exclusive temporary file even though the client can write to the exchange."""
    tmp = path.with_suffix(".writing")
    with tmp.open("x", encoding="utf-8") as stream:
        text = state if error else json.dumps(state, allow_nan=False, separators=(",", ":"))
        json.dump(dict(code=int(error), text=text + "\n"), stream)
    tmp.replace(path.with_suffix(".response"))


def fingerprint(system, payload):
    return digest(json.dumps([system, payload], ensure_ascii=False, allow_nan=False, separators=(",", ":")))


class Bridge:
    """Keep a submission pending until the next measured frame or terminal state."""

    def __init__(self, case, directory: Path, session_id, timeout, start):
        self.directory = directory
        self.timeout = timeout
        self.start = start
        self.client = self.pending = None
        self.step = 0
        self.case = case
        self.public = dict(id=session_id, task=case.task, shot=case.shot, max_steps=case.max_steps)

    def _event(self, event, **fields):
        with (self.directory / "events.jsonl").open("a", encoding="utf-8") as out:
            record = dict(event=event, step=self.step, at=now(), **fields)
            out.write(json.dumps(record, allow_nan=False) + "\n")

    def _publish(self, status, reason=None):
        state = dict(self.public, status=status, step=self.step, reason=reason)
        write_json(self.directory / "status.json", dict(state, updated_at=now()))
        return state

    def _reply(self, state):
        respond(self.pending, state)
        self.pending = None

    def complete(self, *, system, payload):
        if self.client is None:
            self.client = self.start()
        case = self.case
        if (payload["task"], payload["strategy"], payload["horizon"], payload["repeat"]) != (
            case.task,
            case.strategy,
            case.horizon,
            case.repeat,
        ):
            raise ValueError("Observation and assigned case disagree")
        self.step = payload["step"]
        state = self._publish("ready")
        state.update(revision=secrets.token_hex(16), system=system, payload=payload)
        key = fingerprint(system, payload)
        opened = monotonic()
        self._event("ready", input_sha256=key)
        observed = None
        if self.pending:
            self._reply(state)
            observed = monotonic()
            self._event("observed", input_sha256=key)

        while monotonic() - opened < self.timeout:
            if reason := self.client.failure():
                if reason == "token_limit":
                    self._event(reason, request_index=self.client.cutoff_index(), input_sha256=key)
                raise ProviderError(reason)
            paths = list(self.client.exchange.glob("*.request"))
            if not paths:
                sleep(0.025)
                continue
            if len(paths) != 1:
                raise ProviderError("concurrent_requests")
            path = paths[0]
            try:
                args = read_request(path)
            except (OSError, ValueError):
                raise ProviderError("invalid_client_command") from None
            if args[0] == "observe":
                if observed is None:
                    observed = monotonic()
                    self._event("observed", input_sha256=key)
                respond(path, state)
                continue
            if observed is None or args[1] != state["revision"]:
                self._event("conflict")
                respond(path, "Revision conflict. Observe the state before any new decision.", error=True)
                continue
            received = monotonic()
            self.pending = path
            self._event(
                "submitted",
                input_sha256=key,
                reply_sha256=digest(args[2]),
                ready_to_submit_s=received - opened,
                read_to_submit_s=received - observed,
            )
            self._publish("processing")
            return Completion(args[2])
        raise ProviderError("decision_timeout")

    def _end(self, status, reason):
        state = self._publish(status, reason)
        self._event(status, reason=reason)
        if self.pending:
            self._reply(state)
            self.client.wait_for_exit()

    def finish(self, result):
        self.step = result["steps"]
        code = (
            "error"
            if result["status"] == "model_error" and result["reason"] != "invalid_reply"
            else "finished"
        )
        self._end(code, result["reason"])

    def abort(self):
        self._end("error", "evaluator_stopped")
