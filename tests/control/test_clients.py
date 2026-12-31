"""Credential-free client tests, including completed and truncated Messages streams."""

import io
import json
import os
from email.message import Message
from unittest.mock import Mock

import pytest

from plasma_harness.bridge import Bridge
from plasma_harness.clients import codex, deepseek, doctor
from plasma_harness.clients.common import literal_command
from plasma_harness.clients.messages import MAX_TOKENS, MODEL, Messages, endpoint
from plasma_harness.prompts import render
from plasma_harness.study import build_case

REVISION = "a" * 32
OBSERVE = "python3 -I control.py observe"
SUBMIT = f"""python3 -I control.py submit {REVISION} '{{"volts_V":[[0,0,0,0,0,0,0]]}}'"""


@pytest.mark.parametrize(
    "command,expected",
    [
        (OBSERVE, "observe"),
        (SUBMIT, "submit"),
        (OBSERVE + " | cat", None),
        (OBSERVE + " && " + OBSERVE, None),
        ("python3 -I control.py submit wrong '{}'", None),
        ("python3 -I control.py observe\nexit", None),
        ("python3 control.py observe", None),
    ],
)
def test_command_filter(command, expected):
    assert literal_command("bash", {"command": command}) == expected
    assert codex.command_label(command) == expected
    assert literal_command("bash", {"command": command, "timeout": 1}) is None
    assert literal_command("other", {"command": command}) is None


def test_cli_options_and_whitelisted_environment(monkeypatch, tmp_path):
    monkeypatch.setattr(codex, "_binary", lambda: "/opt/codex/bin/codex.js")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "fixture-only")
    args = codex.command(tmp_path, "xhigh")
    assert args[1] == "exec" and args[-1] == "-"
    assert {
        "--ephemeral",
        "--skip-git-repo-check",
        "--ignore-user-config",
        'model_reasoning_effort="xhigh"',
        'web_search="disabled"',
        "permissions.fua.network.enabled=false",
    }.issubset(args)
    assert "DEEPSEEK_API_KEY" not in codex._env()
    assert codex.command_label("/bin/bash -lc 'python3 -I control.py observe'") == "observe"


@pytest.mark.parametrize(
    "url",
    [
        "http://example.com/v1",
        "https://example.com/v1?a=b",
        "https://user@example.com/v1",
        "https://example.com/messages",
    ],
)
def test_relay_requires_explicit_https_root(monkeypatch, url):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "fixture-only")
    monkeypatch.setenv("DEEPSEEK_BASE_URL", url)
    with pytest.raises(ValueError):
        endpoint()


class Response(io.BytesIO):
    status = 200
    headers = Message()


Response.headers["Content-Type"] = "text/event-stream"


def response(command=None, reason=None):
    events = [
        dict(
            type="message_start",
            message=dict(
                id="msg_1",
                type="message",
                model=MODEL,
                role="assistant",
                content=[],
                stop_reason=None,
                usage=dict(input_tokens=1, output_tokens=0),
            ),
        )
    ]
    if command is not None:
        block = dict(type="tool_use", id="test_tool", name="bash", input={})
        delta = dict(type="input_json_delta", partial_json=json.dumps({"command": command}))
    else:
        block = dict(type="text", text="")
        delta = dict(type="text_delta", text="Test finished.")
    events.extend(
        [
            dict(type="content_block_start", index=0, content_block=block),
            dict(type="content_block_delta", index=0, delta=delta),
            dict(type="content_block_stop", index=0),
            dict(
                type="message_delta",
                delta=dict(stop_reason=reason or ("tool_use" if command else "end_turn"), stop_sequence=None),
                usage=dict(output_tokens=1),
            ),
            dict(type="message_stop"),
        ]
    )
    return Response(
        "".join("event: " + x["type"] + "\ndata: " + json.dumps(x) + "\n\n" for x in events).encode()
    )


def packet():
    return dict(
        model=MODEL,
        stream=True,
        output_config={"effort": "max"},
        thinking={"type": "enabled"},
        max_tokens=MAX_TOKENS,
        messages=[],
        private_field="local",
    )


@pytest.mark.parametrize(
    "value,reason,error",
    [
        (SUBMIT, None, None),
        (OBSERVE, "max_tokens", "token_limit"),
        (OBSERVE + "; exit", None, "unexpected_tool_command"),
    ],
)
def test_relay_only_releases_complete_allowed_commands(tmp_path, value, reason, error):
    fake = Mock(return_value=response(value, reason))
    relay = Messages(tmp_path, "fixture-only", "max", fake)
    sent = []
    if error:
        with pytest.raises(RuntimeError):
            relay(packet(), sent.append)
        assert not sent and relay.error == error
        with pytest.raises(RuntimeError):
            relay(packet(), sent.append)
    else:
        relay(packet(), sent.append)
        assert b"message_stop" in sent[-1]
    fake.assert_called_once()
    assert b"private_field" not in fake.call_args.args[2]
    record = (tmp_path / "api-usage.jsonl").read_text()
    assert "fixture-only" not in record and "control.py" not in record
    assert json.loads(record)["usage"] == {"input_tokens": 1, "output_tokens": 1}


def test_effort_mismatch_never_sent(tmp_path):
    fake = Mock()
    relay = Messages(tmp_path, "fixture-only", "low", fake)
    with pytest.raises(ValueError, match="config_mismatch"):
        relay(packet(), Mock())
    fake.assert_not_called()


@pytest.mark.skipif(os.getenv("FUABENCH_CLIENT_TESTS") != "1", reason="Optional native clients")
def test_native_clients_with_local_messages_fixture(tmp_path, monkeypatch):
    """Exercise real native binaries without a model, network access or an API key."""
    doctor("codex-cli", "ultra")
    doctor("deepseek-harness", "max")
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    calls = []

    def fixture(route, token, body, timeout):
        calls.append(json.loads(body))
        if len(calls) == 1:
            return response(OBSERVE)
        if len(calls) == 2:
            assert REVISION in str(calls[-1]["messages"])
            return response(SUBMIT)
        assert len(calls) == 3 and "finished" in str(calls[-1]["messages"])
        return response()

    case = build_case("T1", steps=1)
    relay = Messages(tmp_path, "fixture-only", "max", fixture)
    session_id = "b" * 32
    with deepseek._start(relay, "max", render(case), session_id) as client:
        bridge = Bridge(case, tmp_path, session_id, 45, lambda: client)
        monkeypatch.setattr("plasma_harness.bridge.secrets.token_hex", lambda size: REVISION)
        action = bridge.complete(
            system="Isolated test.", payload=dict(task="T1", strategy="A1", horizon=1, repeat=1, step=0)
        )
        assert json.loads(action.text) == {"volts_V": [[0] * 7]}
        bridge.finish(dict(steps=1, status="completed", reason="planned_cutoff"))
        assert len(calls) == 3 and client.proc.returncode == 0 and relay.error is None
