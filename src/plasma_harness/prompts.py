"""Frozen A1 instructions and versioned, measured-only CLI assignments."""

from hashlib import sha256

PROTOCOL = "plasma-harness-a1-v2"
PROTOCOLS = {"A1": PROTOCOL, "A2": "plasma-harness-a2-v1", "A3": "plasma-harness-a3-v1"}

COMMON = """Control one offline plasma simulation as the sole language-model decision maker.
Use this fresh session for exactly one episode. Follow the supplied English task
instructions and the public observation for the current step. Respect the channel
order and each inclusive voltage bound. The simulation waits for your decision.

Use your own model reasoning for every new action. Do not use another model,
a human adviser, a calculator, external data, tools for computation, or a
controller such as PID, MPC, RL, a trained policy, search or optimization.
Do not write, execute or reuse code to choose, check, generate or repeat actions.
Do not inspect source code, hidden state, scores, logs, credentials, network
traffic, other sessions or simulator internals. Do not reset, fork or replay.

At each ready state, read the current task and observation. Choose exactly one
row of seven absolute voltages in volts. The action must be a JSON object with
the single key "volts_V" whose value is a matrix of shape 1 by 7 containing
finite JSON numbers. Submit only that object through the assigned interface.
An invalid action ends the episode. Wait for the next observation, then decide
again. Do not queue future values or automate the loop. Each action advances
one millisecond. Repeated observations may reflect sensor delay.

If delivery is uncertain, read the state without resubmitting. Do not repeat
a submission for the same frame. If the outcome is still unclear, stop and
report the issue. Continue until the episode ends or the interface reports an
error. Report only the task, shot, final step count, visible termination reason
and any interface problems. Do not infer an unreported score.
"""


def common_for(strategy):
    """Vary only the required action block and feedback schedule across strategies."""
    if strategy == "A1":
        return COMMON
    before, _, tail = COMMON.partition("At each ready state,")
    _, _, after = tail.partition("If delivery is uncertain,")
    schedule = {
        "A2": (
            "four rows",
            "4 by 7",
            "The evaluator applies the four rows in order, one millisecond per row.",
        ),
        "A3": ("one row", "1 by 7", "The evaluator holds that row for four consecutive milliseconds."),
    }
    rows, shape, action = schedule[strategy]
    return (
        before
        + f"""At each ready state, read the current task and observation. Choose exactly {rows}
of seven absolute voltages in volts. The action must be a JSON object with
the single key "volts_V" whose value is a matrix of shape {shape} containing
finite JSON numbers. Submit only that object through the assigned interface.
{action}
There is no new feedback inside a block. Even if fewer than four steps remain,
submit the full matrix. The evaluator stops at the planned episode length.
An invalid action ends the episode. Wait for the next observation, then decide
again. Do not queue additional blocks or automate the loop.
Repeated observations may reflect sensor delay.

If delivery is uncertain,"""
        + after
    )


INTERFACE = """Use only the supplied read-only Python client in the assigned workspace.
Run `python3 -I control.py observe` to read the current state. For a decision,
run `python3 -I control.py submit REVISION 'ACTION_JSON'` once. Replace REVISION
with the current revision and ACTION_JSON with your literal JSON action.
Read the resulting state. Use only these two commands, one at a time, with
literal arguments. No scripts, pipes, loops, substitutions or other commands."""


def task_brief(case):
    """Only repeat task information already exposed to this controller."""
    spec = case.spec()
    limits, units = spec["tolerances"], spec["units"]
    lines = [
        f"Run {case.task} on EXL-50U shot {case.shot}, {case.strategy}, up to {case.max_steps} "
        + ("step." if case.max_steps == 1 else "steps.")
    ]
    if case.task == "T4":
        lines.extend(
            [
                "Track the changing Ip, Rmin, Rmax and kappa references during the ramp and flat-top.",
                "Prioritize Rmin and Rmax while keeping all four errors in band together.",
                "Read the latest history target and the next ten future_targets at every step.",
                "Use the time of each reference. Ip is in kA. The internal controller stabilizes Z.",
                "Maximum absolute errors",
            ]
        )
    else:
        lines.append(
            {
                "T1": "Control the magnetic-axis radius R, vertical position Z and plasma current Ip together.",
                "T2": "Maintain the divertor configuration by tracking Ip, Rmin, Rmax and kappa together.",
                "T3": "Reach and maintain the XPT configuration. Track Ip, Rmin and Rmax with four valid X-points.",
            }[case.task]
        )
        lines.append(spec["Z_control"] if case.task == "T1" else "The internal controller stabilizes Z.")
        lines.extend(
            [
                "Ip is in A in the observation JSON. A chart labeled kA uses kiloamperes.",
                "Fixed targets and inclusive tolerances",
            ]
        )
    for field, limit in limits.items():
        if field.startswith(("primary_", "secondary_")):
            continue
        unit = "" if units[field] == "1" else " " + units[field]
        reference = "" if case.task == "T4" else f"{spec['targets'][field]:.10g} +/- "
        lines.append(f"- {field}  {reference}{limit:.10g}{unit}")
    if case.task == "T3":
        targets = spec["targets"]
        lines.append("Target (R, Z) in metres, in observation order")
        for i, label in enumerate(("Upper secondary", "Upper primary", "Lower primary", "Lower secondary")):
            lines.append(f"- {label}  ({targets['x_r'][i]:.10g}, {targets['x_z'][i]:.10g})")
        lines.append("For each upper/lower pair, meet both RMS limits. A missing point is invalid.")
        for pair in ("primary", "secondary"):
            lines.append(
                f"- {pair.title()}  RMS(R-Z distance) <= {limits[pair + '_position']:.10g} m, "
                f"RMS(x_fx - FB) <= {limits[pair + '_flux']:.10g} Wb/rad"
            )
    lines.extend(
        [
            "Maximize time with all targets in band. Avoid disruption and excessive coil currents.",
            "Before the first action, wait for Ready and verify the task, shot and step "
            f"0 of {case.max_steps}.",
            "Stop and report a mismatch. Start immediately once verified.",
            "Use the current channels, low and high arrays for voltage order and bounds.",
        ]
    )
    return "\n".join(lines) + "\n"


def render(case):
    return task_brief(case) + "\n" + common_for(case.strategy) + "\n" + INTERFACE + "\n"


def digest(text):
    return sha256(text.encode()).hexdigest()
