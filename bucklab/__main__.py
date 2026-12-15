"""Run BuckLab with: python -m bucklab --help."""

from __future__ import annotations

import argparse
import csv
import json
import sys

from .model import BuckInputs, BuckResult, analyze


def _report_text(result: BuckResult) -> str:
    p = result.inputs
    rows = [
        f"{result.mode} | R={p.r_ohm:.6g} ohm | boundary R={result.critical_load_ohm:.6g} ohm",
        f"  Vin={p.vin_v:.6g} V, D={p.duty:.6g}, L={p.l_h:.6g} H, C={p.c_f:.6g} F, f={p.fs_hz:.6g} Hz",
        f"  Vout={result.output_voltage_v:.8g} V, Iout={result.output_current_a:.8g} A",
        f"  iL(min/peak)={result.inductor_current_min_a:.8g}/{result.inductor_current_peak_a:.8g} A",
        f"  Inductor ripple={result.inductor_ripple_pp_a:.8g} A p-p",
        f"  Capacitive ripple={result.capacitor_ripple_pp_v:.8g} V p-p ({result.ripple_ratio:.4%} of Vout)",
        f"  Duty/diode/idle fractions={p.duty:.6g}/{result.diode_fraction:.6g}/{result.idle_fraction:.6g}",
    ]
    if result.small_ripple_caution:
        rows.append("  CAUTION: Estimated voltage ripple is at least 5%; revisit the small-ripple assumption.")
    return "\n".join(rows)


def main(argv: list[str] | None = None) -> int:
    cli = argparse.ArgumentParser(description="Ideal asynchronous buck, fixed duty, resistive load, steady state.")
    cli.add_argument("--vin-v", type=float, required=True, help="positive DC input voltage in volts")
    cli.add_argument("--duty", type=float, required=True, help="on-time fraction, strictly between 0 and 1")
    cli.add_argument("--l-h", type=float, required=True, help="inductance in henries")
    cli.add_argument("--c-f", type=float, required=True, help="capacitance in farads; ESR and ESL are not modeled")
    cli.add_argument("--fs-hz", type=float, required=True, help="switching frequency in hertz")
    cli.add_argument("--r-ohm", type=float, nargs="+", required=True, help="one or more load resistances in ohms")
    cli.add_argument("--format", choices=("text", "json", "csv"), default="text", help="report format (default: text)")
    args = cli.parse_args(argv)
    try:
        results = [
            analyze(BuckInputs(args.vin_v, args.duty, args.l_h, args.c_f, args.fs_hz, r))
            for r in args.r_ohm
        ]
    except ValueError as exc:
        cli.error(str(exc))

    if args.format == "text":
        print("BuckLab: ideal steady state (small-ripple approximation)")
        print("\n\n".join(_report_text(result) for result in results))
    else:
        records = [result.as_record() for result in results]
        if args.format == "json":
            print(json.dumps({"schema_version": 1, "cases": records}, indent=2, allow_nan=False))
        else:
            writer = csv.DictWriter(sys.stdout, fieldnames=list(records[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(records)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
