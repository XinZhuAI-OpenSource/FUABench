"""Entry point in the isolated agent namespace, with no access to gateway credentials."""

import http.client
import json
import os
import socket
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Thread


class Forward(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        if self.path != "/v1/messages":
            return self.send_error(404)
        n = int(self.headers.get("content-length", "0"))
        if not 0 < n <= 16 * 1024 * 1024:
            return self.send_error(413)
        with socket.socket(socket.AF_UNIX) as sock:
            sock.settimeout(650)
            sock.connect("/run/fua/gateway.sock")
            conn = http.client.HTTPConnection("localhost")
            conn.sock = sock
            headers = {"Content-Type": "application/json"}
            if self.headers.get("x-deepseek-harness-compact") == "1":
                headers["x-deepseek-harness-compact"] = "1"
            conn.request("POST", "/v1/messages", self.rfile.read(n), headers)
            with conn.getresponse() as r:
                self.send_response(r.status)
                self.send_header("Content-Type", r.getheader("Content-Type", "text/event-stream"))
                self.send_header("Connection", "close")
                self.end_headers()
                while chunk := r.read1(65536):
                    self.wfile.write(chunk)


def main():
    sys.path.insert(0, "/opt/dsh")
    from deepseek_harness import DeepSeekHarness

    os.umask(0o077)
    spec = json.load(sys.stdin)
    if (
        Path("/var/run/docker.sock").exists()
        or os.environ.get("DEEPSEEK_API_KEY")
        or any(iface != "lo" for _, iface in socket.if_nameindex())
    ):
        raise RuntimeError("An isolated runtime is required")
    Path("/tmp/home").mkdir(mode=0o700, exist_ok=True)
    Path("/tmp/dsh").mkdir(mode=0o700, exist_ok=True)
    # In sdk-minimal 0.3.0rc2, summaries use the provider's default effort
    # and the compaction plugin's own cap, independent of the root agent.
    patch = Path("/tmp/dsh/episode.patch.yml")
    patch.write_text(
        json.dumps(
            [
                {
                    "id": "llm-deepseek",
                    "config": {
                        "apiKeyEnv": "DEEPSEEK_API_KEY",
                        "defaultContextWindow": 1_000_000,
                        "streamIdleTimeoutMs": 172_800_000,
                        "reasoningEffort": spec["effort"],
                    },
                },
                {"id": "compaction-basic", "config": {"maxTokens": spec["max_tokens"]}},
            ]
        ),
        encoding="utf-8",
    )
    with HTTPServer(("127.0.0.1", 0), Forward) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        env = {
            "DSH_TELEMETRY_DISABLED": "1",
            "DSH_TELEMETRY_MODE": "DISABLED",
            "NO_PROXY": "localhost,127.0.0.1",
        }
        with DeepSeekHarness(
            dsh_home="/tmp/dsh",
            profile="sdk-minimal",
            cwd="/work",
            env=env,
            patches=(str(patch),),
            provider="deepseek-official",
            model=spec["model"],
            base_url=f"http://127.0.0.1:{server.server_port}/v1",
            api_key="local-relay-only",
            max_tokens=spec["max_tokens"],
            reasoning_effort=spec["effort"],
            initialize_timeout_seconds=60,
        ) as dsh:
            print(json.dumps({"event": "initialized"}), flush=True)
            if spec.get("prompt"):
                response = dsh.run(spec["prompt"], session_id=spec["session_id"])
                print(
                    json.dumps(
                        {
                            "event": "closed",
                            "ok": response.finish_reason != "error",
                            "same_session": response.session_id == spec["session_id"],
                        }
                    ),
                    flush=True,
                )
                if response.finish_reason == "error":
                    return 2
        return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(json.dumps({"event": "error", "type": type(exc).__name__}), flush=True)
        raise SystemExit(1)
