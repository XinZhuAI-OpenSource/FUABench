"""Plan, run and verify the two supported external control clients."""

import argparse
from pathlib import Path

from plasma_bench.hfm.service import ACCESS_CONTACT
from plasma_bench.measurement import PROFILES
from plasma_bench.prompts import instructions
from plasma_bench.protocol import STRATEGIES

from .prompts import render
from .study import CLIENTS, EQUILIBRIA, LEGACY_SEEDS, SEED_SETS, TASKS, Episode, build_case, describe, select


def _case_options(parser, *, single):
    parser.add_argument("--task", choices=TASKS, required=single)
    initial = parser.add_mutually_exclusive_group()
    initial.add_argument("--shot", help="HFM shot identifier, e.g. 21747_lin")
    initial.add_argument("--equilibrium", type=str.upper, choices=EQUILIBRIA, help="Initial equilibrium in the paper")
    parser.add_argument("--strategy", choices=STRATEGIES, default="A1" if single else None)
    parser.add_argument(
        "--seed-set", choices=SEED_SETS, default="seed01" if single else None,
        type=lambda value: LEGACY_SEEDS.get(value, value),
    )
    parser.add_argument("--profile", choices=PROFILES, default="high" if single else None)
    if single:
        parser.add_argument("--steps", type=int, help="Shorten a case for validation")


def _client_options(parser, *, single):
    parser.add_argument("--client", choices=CLIENTS, required=single)
    parser.add_argument("--effort", help="Reasoning effort, specific to the selected client")


def register(commands):
    access = f"To reproduce control experiments or test a model with HFM, email {ACCESS_CONTACT}."
    cli = commands.add_parser("control", help=__doc__, allow_abbrev=False, epilog=access)
    sub = cli.add_subparsers(dest="action", required=True, parser_class=argparse.ArgumentParser)
    for name, help_text in (
        ("plan", "List the published cases without starting a client"),
        ("run", "Preview one case or execute it with a fresh client"),
        ("study", "Run a filtered subset of the published roster serially"),
        ("prompt", "Print the exact English opening or observation instructions"),
        ("check", "Test HFM using zero volts without a model"),
        ("doctor", "Check the selected client's version and sandbox without model calls"),
        ("report", "Recompute control scores from saved truth frames"),
    ):
        p = sub.add_parser(name, allow_abbrev=False, help=help_text)
        if name in {"run", "study", "check"}:
            p.epilog = access
        if name in {"plan", "study", "run", "prompt", "check"}:
            _case_options(p, single=name in {"run", "prompt", "check"})
        if name in {"plan", "study", "run", "doctor"}:
            _client_options(p, single=name in {"run", "doctor"})
        if name in {"plan", "study"}:
            p.add_argument("--brief", action="store_true")
        if name in {"study", "run"}:
            p.add_argument(
                "--execute", action="store_true", help="Allow real, potentially billable model calls"
            )
            p.add_argument("--timeout-s", type=int, default=3600, help="Per-decision deadline in seconds")
        if name == "study":
            p.add_argument("--max-episodes", type=int, help="Required upper bound for execution")
        if name == "prompt":
            p.add_argument("--observation", action="store_true")
        if name in {"study", "run", "check"}:
            p.add_argument("--output-dir", type=Path, required=name == "check", help="New private directory")
        if name == "report":
            p.add_argument("roots", type=Path, nargs="+")
            p.add_argument("--brief", action="store_true")


def execute(args):
    if args.action == "report":
        from .report import report

        return report(args.roots, brief=args.brief)
    if args.action == "doctor":
        from .clients import doctor

        return doctor(args.client, args.effort or CLIENTS[args.client].efforts[0])

    if args.equilibrium is not None:
        args.shot = EQUILIBRIA[args.equilibrium]
    if args.action in {"plan", "study"}:
        fields = ("client", "effort", "task", "shot", "strategy", "seed_set", "profile")
        episodes = select(**{key: getattr(args, key) for key in fields})
    else:
        steps = args.steps
        if args.action == "check":
            steps = 1 if steps is None else steps
            if not 1 <= steps <= 10:
                raise ValueError("Use 1 to 10 steps for a simulator check")
        case = build_case(
            args.task,
            args.shot,
            steps=steps,
            seed_set=args.seed_set,
            strategy=args.strategy,
            profile=args.profile,
        )
        if args.action == "prompt":
            print(instructions(case) if args.observation else render(case), end="")
            return None
        if args.action == "check":
            from .engine import check

            return check(case, args.output_dir)
        effort = args.effort or CLIENTS[args.client].efforts[0]
        episodes = [Episode(args.client, effort, args.seed_set, case)]

    if args.action == "plan" or not args.execute:
        if getattr(args, "output_dir", None):
            raise ValueError("Preview only. Remove --output-dir or explicitly allow --execute")
        return dict(mode="plan_only", **describe(episodes, brief=getattr(args, "brief", False)))
    if not args.output_dir or args.timeout_s <= 0:
        raise ValueError("Execution requires a new --output-dir and a positive decision timeout")
    if args.action == "study" and (args.max_episodes is None or args.max_episodes < len(episodes)):
        raise ValueError(f"--max-episodes must cover all {len(episodes)} selected episodes")
    from .engine import run

    return run(episodes, args.output_dir, timeout=args.timeout_s)
