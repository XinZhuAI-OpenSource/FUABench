"""Isolated command-line client for one FUABench control episode."""

import json
import os
import re
import secrets
import sys
import time
from pathlib import Path


def main(args):
    if not (
        args == ["observe"]
        or (len(args) == 3 and args[0] == "submit" and re.fullmatch("[a-f0-9]{32}", args[1]))
    ):
        print("Usage: python3 -I control.py observe | submit REVISION 'REPLY'", file=sys.stderr)
        return 2
    box = Path(__file__).parent / "exchange"
    name = secrets.token_hex(12)
    path = box / (name + ".pending")
    path.write_text(json.dumps(args), encoding="utf-8")
    path.replace(box / (name + ".request"))
    response = box / (name + ".response")
    end = time.monotonic() + 310
    while time.monotonic() < end:
        if response.is_file():
            data = json.loads(response.read_text(encoding="utf-8"))
            response.unlink()
            print(data["text"], file=sys.stderr if data["code"] else sys.stdout, end="")
            return data["code"]
        time.sleep(0.04)
    print("Delivery uncertain. Run python3 -I control.py observe. Do not resend.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    os.umask(0o077)
    raise SystemExit(main(sys.argv[1:]))
