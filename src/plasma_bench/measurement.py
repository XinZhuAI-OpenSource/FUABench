"""Noise scale and observation delay for the three measurement conditions."""

from typing import NamedTuple


class Measurement(NamedTuple):
    scale: float
    delay: int


PROFILES = {
    "high": Measurement(1.0, 6),
    "half": Measurement(0.5, 3),
    "zero": Measurement(0.0, 0),
}
