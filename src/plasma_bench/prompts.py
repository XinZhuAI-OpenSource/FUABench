"""English observation instructions shared by both control clients."""

VERSION = "plasma-control-en-v1"

_HFM = (
    "Control an offline EXL-50U plasma simulation. Reach all spec.targets simultaneously "
    "within spec.tolerances as soon as possible and keep them there. Avoid disruption "
    "and respect all coil current limits throughout the episode. "
    "history contains up to 16 frames, oldest first, each with measurements and the previous "
    "requested voltages. Each step lasts 1 ms. {measurement} "
    "Ip and I_PF are in A. I_PF lists CS, PF1 through PF10, then VS. "
    "R is the magnetic-axis major radius and Rc is the radial midpoint of the boundary. "
    "Positions are in m and parsed fluxes in Wb/rad. "
    "Request seven absolute voltages in V in channels order, within low and high inclusive. "
    "Each paired supply drives both coils at the same voltage. Supplies have slew limits. "
    "The VS full-scale voltage is 80 V. When pid_z is true an internal PID stabilizes Z "
    "and no direct effect of external VS requests was observed. When false, control VS yourself. "
    "Return only a JSON object with the single key volts_V. Its value must be a numeric matrix "
    "with horizon rows and seven columns. Each row is held in order for repeat steps."
)

_RAMP = (
    "Track the time-varying target of an offline EXL-50U plasma simulation. "
    "Keep all four errors within tolerances together, with priority on Rmin and Rmax. "
    "Avoid disruption and excessive coil currents. Ip is in kA, Rmin and Rmax in m, "
    "and kappa is dimensionless. An internal PID controls vertical position. "
    "The 11 history rows run from oldest to current at 1 ms intervals. Each row contains "
    "the received measurement, the target at receipt time, and the previous voltage request. "
    "{measurement} "
    "The initial measurement fills missing samples and 0 V marks missing requests. "
    "future_targets gives the targets for the next ten steps in order. "
    "Request seven absolute voltages in V in channels order within low and high inclusive. "
    "Each PF pair shares a request. Supply delays are 2 to 5 ms on CS and PF, "
    "0 to 1 ms on VS. Supplies have slew limits. "
    "Return only a JSON object with the single key volts_V. Its value must be a numeric matrix "
    "with horizon rows and seven columns. Each row is held in order for repeat steps."
)


def instructions(case):
    """Keep sensor descriptions synchronized with the public observation."""
    ramp = case.task == "T4"
    if case.profile == "zero":
        measurement = "Measurements have no added noise or measurement delay."
    else:
        delay = {"high": "six", "half": "three"}[case.profile]
        if ramp:
            measurement = f"Measurements have a {delay}-step delay and Gaussian noise with the given standard deviations."
        else:
            measurement = (
                f"Measurements include noise and a {delay}-step delay. "
                "The initial measurement repeats during the delay."
            )
    return (_RAMP if ramp else _HFM).format(measurement=measurement)
