"""The four control tasks, paired disturbance seeds and published client settings."""

from collections import Counter
from dataclasses import dataclass
from itertools import product

from plasma_bench import prompts, ramp
from plasma_bench.hfm import plan
from plasma_bench.hfm.service import simulator_spec
from plasma_bench.measurement import PROFILES
from plasma_bench.protocol import STRATEGIES

from .prompts import PROTOCOLS, common_for, digest, render, task_brief

TASK_SCHEMA = plan.VERSION
TASKS = ("T1", "T2", "T3", "T4")
# Keep the order of the four pairs within each original eight-episode batch.
BATCH_ORDER = ("T2", "T1", "T4", "T3")
# Table 1 and §4.1 of arXiv:2612.49909. The order of the two shots in the
# archived batches differs from the order of the equilibria in the paper.
EQUILIBRIA = {"I1": "21747_lin", "I2": "23372", "I3": "21311_150", "I4": "21316_150"}
INITIAL_BY_SHOT = {shot: name for name, shot in EQUILIBRIA.items()}
# Time in the experimental EXL-50U discharge from which HFM was initialized.
# This provenance is independent of the simulation clock and control horizon.
EQUILIBRIUM_TIME_MS = {"I1": 300, "I2": 300, "I3": 150, "I4": 150}
LEGACY_SEEDS = {"seed0": "seed01", "seed2": "seed02", "seed3": "seed03"}
SEED_SETS = {
    "seed01": {"23372": 20101, "21747_lin": 20201, "21311_150": 30101, "21316_150": 30201},
    "seed02": {"23372": 20102, "21747_lin": 20202, "21311_150": 30102, "21316_150": 30202},
    "seed03": {"23372": 20103, "21747_lin": 20203, "21311_150": 30103, "21316_150": 30203},
}


@dataclass(frozen=True)
class Client:
    version: str
    model: str
    efforts: tuple[str, ...]


CLIENTS = {
    "codex-cli": Client("0.177.3", "gpt-6.3-astra", ("ultra", "max", "xhigh")),
    "deepseek-harness": Client("0.3.0rc2", "deepseek-flash", ("max", "high", "low")),
}


def shots(task):
    if task not in TASKS:
        raise ValueError("Expected T1, T2, T3 or T4")
    return ramp.SHOTS if task == "T4" else plan.SHOTS


def build_case(task, shot=None, *, steps=None, strategy="A1", seed_set="seed01", profile="high"):
    eligible = shots(task)
    if shot is None:
        shot = eligible[0]
    if shot not in eligible or seed_set not in SEED_SETS:
        raise ValueError(f"{task} requires a valid seed set and one of {eligible}")
    seed = SEED_SETS[seed_set][shot]
    if task == "T4":
        return ramp.Case(shot, seed, strategy, max_steps=steps, profile=profile)
    track = "external-z" if task == "T1" else "competition"
    return plan.Case(task, shot, seed, strategy, track, "R", 400 if steps is None else steps, profile)


@dataclass(frozen=True)
class Episode:
    client: str
    effort: str
    seed_set: str
    case: plan.Case | ramp.Case

    def __post_init__(self):
        if self.client not in CLIENTS or self.effort not in CLIENTS[self.client].efforts:
            raise ValueError("Choose a supported reasoning effort for this client")
        c = self.case
        if c != build_case(
            c.task, c.shot, steps=c.max_steps, strategy=c.strategy, seed_set=self.seed_set, profile=c.profile
        ):
            raise ValueError("Case and registered seed set disagree")

    def describe(self):
        c = self.case
        settings = CLIENTS[self.client]
        return dict(
            client=self.client,
            client_version=settings.version,
            model=settings.model,
            effort=self.effort,
            task=c.task,
            initial_equilibrium=INITIAL_BY_SHOT[c.shot],
            equilibrium_time_ms=EQUILIBRIUM_TIME_MS[INITIAL_BY_SHOT[c.shot]],
            shot=c.shot,
            strategy=c.strategy,
            profile=c.profile,
            seed_set=self.seed_set,
            seed=c.seed,
            max_steps=c.max_steps,
            measurement_delay_steps=PROFILES[c.profile].delay,
            max_decisions=c.describe()["max_decisions"],
            registered=registered(self.client, c.strategy, c.profile, self.seed_set),
            protocol=PROTOCOLS[c.strategy],
            common_sha256=digest(common_for(c.strategy)),
            task_sha256=digest(task_brief(c)),
            prompt_sha256=digest(render(c)),
            system_sha256=digest(prompts.instructions(c)),
        )


def registered(client, strategy, profile, seed_set):
    """All clients use high noise. Codex A1 also covers half and zero noise."""
    if client not in CLIENTS or strategy not in STRATEGIES or seed_set not in SEED_SETS:
        return False
    return profile == "high" or (client == "codex-cli" and strategy == "A1" and profile in ("half", "zero"))


def roster():
    """Enumerate all three paired seed sets for each published condition and effort."""
    for client, settings in CLIENTS.items():
        conditions = product(STRATEGIES, PROFILES)
        for (strategy, profile), effort, seed_set in product(conditions, settings.efforts, SEED_SETS):
            if not registered(client, strategy, profile, seed_set):
                continue
            for task in BATCH_ORDER:
                for shot in shots(task):
                    case = build_case(task, shot, strategy=strategy, seed_set=seed_set, profile=profile)
                    yield Episode(client, effort, seed_set, case)


def select(**filters):
    """Filter registered runs without filling gaps with synthetic combinations."""
    selected = []
    for episode in roster():
        c = episode.case
        labels = dict(
            client=episode.client,
            effort=episode.effort,
            seed_set=episode.seed_set,
            task=c.task,
            shot=c.shot,
            strategy=c.strategy,
            profile=c.profile,
        )
        if all(value is None or labels[key] == value for key, value in filters.items()):
            selected.append(episode)
    if not selected:
        raise ValueError("No published episodes match the selection")
    return selected


def describe(episodes, *, brief=False):
    rows = [ep.describe() for ep in episodes]
    result = dict(
        task_schema=TASK_SCHEMA,
        episodes=len(rows),
        by_client=dict(Counter(row["client"] for row in rows)),
        by_task=dict(Counter(row["task"] for row in rows)),
        by_equilibrium=dict(Counter(row["initial_equilibrium"] for row in rows)),
        equilibrium_time_ms={
            name: EQUILIBRIUM_TIME_MS[name] for name in EQUILIBRIA
            if any(row["initial_equilibrium"] == name for row in rows)
        },
        by_seed_set=dict(Counter(row["seed_set"] for row in rows)),
        max_decisions=sum(row["max_decisions"] for row in rows),
        simulator=simulator_spec(),
    )
    if not brief:
        result["roster"] = rows
    return result
