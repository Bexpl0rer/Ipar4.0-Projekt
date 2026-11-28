"""Paired, offline Monte Carlo comparison for the greenhouse irrigation model.

Run from the repository root after installing requirements:
    python docs/monte_carlo.py --runs 100 --first-seed 0 \
        --csv docs/monte_carlo_results.csv

The soil model and controller decision function are imported from the project;
no MQTT broker is needed for this repeated strategy comparison.
"""

import argparse
import csv
import math
import statistics
import sys
from pathlib import Path
from random import Random

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from controller import make_command
from soil_model import (
    DEFAULT_NOISE_PP,
    FLOW_L_PER_MIN,
    SIMULATION_MINUTES,
    STEP_MINUTES,
    SoilState,
    advance_step,
    measure_moisture,
)


def run_once(mode: str, seed: int) -> dict:
    state = SoilState()
    rng = Random(seed)
    previous_valve_open = False
    irrigation_minutes = 0
    dry_minutes = [0, 0, 0]
    measured_zones = (2,) if mode == "single" else (1, 2, 3)

    while state.minute < SIMULATION_MINUTES:
        before_percent = state.moisture_percent
        measured_percent = measure_moisture(state, rng, DEFAULT_NOISE_PP)
        measurement = {
            "run_id": f"mc-{seed}-{mode}",
            "minute": state.minute,
            "valve_open": previous_valve_open,
            "moisture_percent": {
                str(zone): measured_percent[zone - 1] for zone in measured_zones
            },
        }
        command = make_command(measurement)
        step = advance_step(state, valve_open=command["valve_open"])

        for index, value in enumerate(before_percent):
            if value < 40.0:
                dry_minutes[index] += STEP_MINUTES
        irrigation_minutes += step.irrigation_minutes
        previous_valve_open = command["valve_open"]
        state = step.state

    return {
        "seed": seed,
        "mode": mode,
        "water_l": irrigation_minutes * FLOW_L_PER_MIN,
        "valve_open_minutes": irrigation_minutes,
        "zone_1_dry_hours_below_40": dry_minutes[0] / 60,
        "zone_2_dry_hours_below_40": dry_minutes[1] / 60,
        "zone_3_dry_hours_below_40": dry_minutes[2] / 60,
    }


def t_critical_975(degrees_of_freedom: int) -> float:
    """Cornish-Fisher approximation to the two-sided 97.5th t quantile."""
    z = statistics.NormalDist().inv_cdf(0.975)
    v = degrees_of_freedom
    return (
        z
        + (z**3 + z) / (4 * v)
        + (5 * z**5 + 16 * z**3 + 3 * z) / (96 * v**2)
        + (3 * z**7 + 19 * z**5 + 17 * z**3 - 15 * z) / (384 * v**3)
    )


def mean_ci(values: list[float]) -> tuple[float, float, float]:
    mean = statistics.mean(values)
    if len(values) < 2:
        return mean, mean, mean
    margin = t_critical_975(len(values) - 1) * statistics.stdev(values) / math.sqrt(len(values))
    return mean, mean - margin, mean + margin


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=100)
    parser.add_argument("--first-seed", type=int, default=0)
    parser.add_argument("--csv", type=Path, default=ROOT / "docs/monte_carlo_results.csv")
    args = parser.parse_args()
    if args.runs < 2:
        parser.error("--runs must be at least 2")

    results = {mode: [] for mode in ("single", "average")}
    for seed in range(args.first_seed, args.first_seed + args.runs):
        for mode in results:
            results[mode].append(run_once(mode, seed))

    args.csv.parent.mkdir(parents=True, exist_ok=True)
    columns = tuple(results["single"][0])
    with args.csv.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        for seed_index in range(args.runs):
            for mode in results:
                writer.writerow(results[mode][seed_index])

    print(f"Runs per mode: {args.runs}; paired seeds: {args.first_seed}..{args.first_seed + args.runs - 1}")
    for metric, label in (
        ("water_l", "Víz (L)"),
        ("zone_3_dry_hours_below_40", "3. zóna 40% alatt (óra)"),
    ):
        print(f"\n{label}")
        for mode, display in (("single", "Single"), ("average", "Average")):
            mean, low, high = mean_ci([row[metric] for row in results[mode]])
            print(f"  {display}: átlag {mean:.3f}; 95% CI [{low:.3f}, {high:.3f}]")
        differences = [b[metric] - a[metric] for a, b in zip(results["single"], results["average"])]
        mean, low, high = mean_ci(differences)
        print(f"  Páros különbség (Average − Single): {mean:.3f}; 95% CI [{low:.3f}, {high:.3f}]")
    print(f"Per-run CSV: {args.csv}")


if __name__ == "__main__":
    main()
