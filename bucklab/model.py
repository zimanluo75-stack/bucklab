"""Ideal fixed-duty asynchronous buck model. All physical inputs are SI."""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, fields
from numbers import Real
from typing import Literal, TypeAlias

Mode: TypeAlias = Literal["CCM", "BOUNDARY", "DCM"]
BOUNDARY_REL_TOL = 1e-12
LARGE_RIPPLE_RATIO = 0.05


def _finite_real(value: Real, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError(f"{label} must be a finite real number")
    try:
        number = float(value)
    except (ValueError, OverflowError) as exc:
        raise ValueError(f"{label} must be a finite real number") from exc
    if not math.isfinite(number):
        raise ValueError(f"{label} must be a finite real number")
    return number


def _positive_derived(value: float, label: str) -> float:
    if not math.isfinite(value) or value <= 0.0:
        raise ValueError(f"{label} is outside the supported numeric range")
    return value


@dataclass(frozen=True)
class BuckInputs:
    """Voltage [V], duty [ratio], inductance [H], capacitance [F], f [Hz], R [ohm]."""

    vin_v: float
    duty: float
    l_h: float
    c_f: float
    fs_hz: float
    r_ohm: float

    def __post_init__(self) -> None:
        for field in fields(self):
            name = field.name
            value = _finite_real(getattr(self, name), name)
            if name == "duty":
                if not 0.0 < value < 1.0:
                    raise ValueError("duty must be strictly between 0 and 1")
            elif value <= 0.0:
                raise ValueError(f"{name} must be greater than 0")
            object.__setattr__(self, name, value)


@dataclass(frozen=True)
class BuckResult:
    inputs: BuckInputs
    mode: Mode
    critical_load_ohm: float
    critical_inductance_h: float
    conduction_parameter: float
    output_voltage_v: float
    voltage_gain: float
    output_current_a: float
    inductor_current_min_a: float
    inductor_current_peak_a: float
    inductor_ripple_pp_a: float
    diode_fraction: float
    idle_fraction: float
    capacitor_ripple_pp_v: float
    ripple_ratio: float
    small_ripple_caution: bool

    def as_record(self) -> dict[str, str | float | bool]:
        """Return one flat record for both JSON and CSV output."""
        result = asdict(self)
        params = result.pop("inputs")
        return {**params, **result}

    def inductor_current_at(self, phase: float) -> float:
        """Sample i_L in amperes at normalized cycle phase t/T in [0, 1]."""
        x = _finite_real(phase, "phase")
        if not 0.0 <= x <= 1.0:
            raise ValueError("phase must be between 0 and 1")
        duty = self.inputs.duty
        if x <= duty:
            return self.inductor_current_min_a + self.inductor_ripple_pp_a * (x / duty)
        if x >= duty + self.diode_fraction:
            return self.inductor_current_min_a
        off_remaining = 1.0 - (x - duty) / self.diode_fraction
        return self.inductor_current_min_a + self.inductor_ripple_pp_a * max(0.0, off_remaining)


def analyze(inputs: BuckInputs) -> BuckResult:
    """Solve the ideal periodic steady state and estimate capacitive ripple."""
    vin, d, inductance, capacitance, frequency, resistance = (
        inputs.vin_v, inputs.duty, inputs.l_h, inputs.c_f, inputs.fs_hz, inputs.r_ohm
    )
    lf = _positive_derived(inductance * frequency, "L·f")
    cf = _positive_derived(capacitance * frequency, "C·f")
    twice_lf = _positive_derived(2.0 * lf, "2·L·f")
    critical_r = _positive_derived(twice_lf / (1.0 - d), "critical load")
    critical_l = _positive_derived((resistance * (1.0 - d) / 2.0) / frequency, "critical inductance")
    k = _positive_derived(twice_lf / resistance, "dimensionless conduction parameter")
    at_boundary = math.isclose(resistance, critical_r, rel_tol=BOUNDARY_REL_TOL)

    if not at_boundary and resistance > critical_r:
        mode: Mode = "DCM"
        # The positive root of a**2 - D*a - K = 0 is the active fraction a.
        root = 0.5 * (d + math.hypot(d, 2.0 * math.sqrt(k)))
        # Evaluating a-D directly loses precision as the freewheel interval shrinks.
        diode = _positive_derived(k / root, "diode fraction")
        active = d + diode
        idle = 1.0 - active
        gain = d / active
        output_v = _positive_derived(vin * gain, "output voltage")
        output_i = _positive_derived(output_v / resistance, "output current")
        minimum = 0.0
        peak = _positive_derived((2.0 * output_i) / active, "peak inductor current")
        current_pp = peak
        voltage_pp = (output_i / cf) * (1.0 - active / 2.0) ** 2
    else:
        mode = "BOUNDARY" if at_boundary else "CCM"
        gain = d
        diode = 1.0 - d
        idle = 0.0
        output_v = _positive_derived(vin * gain, "output voltage")
        output_i = _positive_derived(output_v / resistance, "output current")
        # Classify values within tolerance at the limiting BCM solution.
        current_pp = (2.0 * output_i) if at_boundary else (output_v * (1.0 - d)) / lf
        current_pp = _positive_derived(current_pp, "inductor current ripple")
        minimum = 0.0 if at_boundary else output_i - current_pp / 2.0
        peak = _positive_derived(output_i + current_pp / 2.0, "peak inductor current")
        voltage_pp = (current_pp / 8.0) / cf

    if minimum < 0.0 or idle < 0.0 or not 0.0 < gain <= 1.0:
        raise ValueError("numeric precision insufficient to determine the operating mode")
    voltage_pp = _positive_derived(voltage_pp, "capacitor voltage ripple")
    ratio = _positive_derived(voltage_pp / output_v, "relative capacitor voltage ripple")
    return BuckResult(
        inputs=inputs,
        mode=mode,
        critical_load_ohm=critical_r,
        critical_inductance_h=critical_l,
        conduction_parameter=k,
        output_voltage_v=output_v,
        voltage_gain=gain,
        output_current_a=output_i,
        inductor_current_min_a=minimum,
        inductor_current_peak_a=peak,
        inductor_ripple_pp_a=current_pp,
        diode_fraction=diode,
        idle_fraction=idle,
        capacitor_ripple_pp_v=voltage_pp,
        ripple_ratio=ratio,
        small_ripple_caution=ratio >= LARGE_RIPPLE_RATIO,
    )
