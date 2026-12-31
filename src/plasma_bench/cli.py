"""FUABench single-turn prediction and closed-loop plasma control."""

import argparse
import json
import signal
import sys
from pathlib import Path
from urllib.parse import urlsplit

from . import fusion
from . import reasoning_chat_provider as paired
from .providers import ProviderError
from .suite_config import options


class _Parser(argparse.ArgumentParser):
    def parse_args(self, args=None, namespace=None):
        argv = list(sys.argv[1:] if args is None else args)
        parsed = super().parse_args(argv, namespace)
        if parsed.command not in ("suite", "prediction") or not parsed.config:
            return parsed
        if len(parsed.config) != 1:
            self.error("Use one --config per study")
        try:
            defaults = options(parsed.config[0], **fusion.CONFIG)
        except (OSError, ValueError) as exc:
            self.error(str(exc))
        # Explicit CLI options take precedence over the shared YAML selection.
        return super().parse_args([parsed.command, *defaults, *argv[1:]], namespace)


def parser():
    from plasma_harness.cli import register

    cli = _Parser(description=__doc__, allow_abbrev=False)
    commands = cli.add_subparsers(dest="command", required=True)
    fusion.register(commands)
    commands.add_parser("report", help="Rebuild a stopped prediction study offline").add_argument(
        "study_dir", type=Path
    )
    convert = commands.add_parser("submission", help="Export one prediction condition for the offline scorer")
    convert.add_argument("study_dir", type=Path)
    convert.add_argument("--output", type=Path, required=True)
    convert.add_argument("--model")
    convert.add_argument("--effort")
    convert.add_argument("--seed", type=int)
    convert.add_argument("--replicate", type=int, help="Zero-based replicate number")
    register(commands)
    return cli


def _provider(args):
    url = urlsplit(args.base_url)
    local = url.scheme == "http" and url.hostname in {"localhost", "127.0.0.1", "::1"}
    if (
        not url.hostname
        or url.query
        or url.fragment
        or url.username is not None
        or (url.scheme != "https" and not local)
    ):
        raise ValueError("Use an HTTPS API root without credentials, query or fragment")
    return paired.build_paired(
        model=args.model,
        effort=args.reasoning_effort,
        base_url=args.base_url,
        key_env=args.key_env,
        timeout_s=args.timeout_s,
        custom=True,
    )


def execute(args):
    if args.command == "control":
        from plasma_harness.cli import execute as control

        return control(args)
    from .fusion import runner

    if args.command == "submission":
        return runner.submission(
            args.study_dir,
            args.output,
            model=args.model,
            effort=args.effort,
            seed=args.seed,
            replicate=args.replicate,
        )
    if args.command == "report":
        if not fusion.is_study(args.study_dir / "study.json"):
            raise ValueError("Expected a fusion-v1 study")
        return runner.rebuild(args.study_dir)
    return runner.run(args)


def entrypoint(argv=None):
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    cli = parser()
    try:
        result = execute(cli.parse_args(argv))
        if result is not None:
            print(json.dumps(result, indent=2, allow_nan=False))
        return 0
    except KeyboardInterrupt:
        print("Interrupted.", file=sys.stderr)
        return 130
    except (OSError, ValueError, RuntimeError, ProviderError) as exc:
        print(f"FUABench: {exc}", file=sys.stderr)
        return 1
