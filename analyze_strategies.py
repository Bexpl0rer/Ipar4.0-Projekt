import argparse
import csv
from contextlib import ExitStack
from pathlib import Path
from random import Random
from statistics import fmean, stdev

from controller import DEFAULT_LOWER_THRESHOLD, DEFAULT_UPPER_THRESHOLD, make_command
from soil_model import (
    DEFAULT_NOISE_PP,
    FLOW_L_PER_MIN,
    SIMULATION_MINUTES,
    STEP_MINUTES,
    SoilState,
    advance_step,
    measure_moisture,
)


RUNS = 100
FIRST_SEED = 0
DRY_THRESHOLD_PERCENT = 40.0
T_975_DF_99 = 1.9842169515086827
METRICS = (
    "water_l",
    "dry_zone_hours_total",
    "dry_hours_zone_1",
    "dry_hours_zone_2",
    "dry_hours_zone_3",
)
STEP_CSV_FIELDS = (
    "seed", "mode", "minute", "minute_after_step",
    "decision_moisture_percent", "previous_valve_open", "valve_open",
    "irrigation_minutes", "applied_water_l", "below_threshold_zone_count",
    "dry_zone_hours_in_step",
    "zone_1_before_percent", "zone_2_before_percent", "zone_3_before_percent",
    "zone_1_measured_percent", "zone_2_measured_percent", "zone_3_measured_percent",
    "zone_1_after_percent", "zone_2_after_percent", "zone_3_after_percent",
)


def simulate(mode: str, seed: int, step_writer=None) -> dict[str, float]:
    zones = (2,) if mode == "single" else (1, 2, 3)
    state = SoilState()
    rng = Random(seed)
    previous_valve_open = False
    irrigation_minutes = 0
    dry_minutes = [0, 0, 0]

    for _ in range(SIMULATION_MINUTES // STEP_MINUTES):
        moisture_before = state.moisture_percent
        measured = measure_moisture(state, rng, DEFAULT_NOISE_PP)
        measurement = {
            "run_id": f"seed-{seed}",
            "minute": state.minute,
            "valve_open": previous_valve_open,
            "moisture_percent": {str(zone): measured[zone - 1] for zone in zones},
        }
        command = make_command(
            measurement, DEFAULT_LOWER_THRESHOLD, DEFAULT_UPPER_THRESHOLD
        )
        step = advance_step(state, valve_open=command["valve_open"])
        below_threshold_zone_count = sum(
            value < DRY_THRESHOLD_PERCENT for value in moisture_before
        )

        if step_writer is not None:
            step_writer.writerow({
                "seed": seed,
                "mode": mode,
                "minute": state.minute,
                "minute_after_step": step.state.minute,
                "decision_moisture_percent": command["decision_moisture_percent"],
                "previous_valve_open": int(previous_valve_open),
                "valve_open": int(command["valve_open"]),
                "irrigation_minutes": step.irrigation_minutes,
                "applied_water_l": step.applied_water_l,
                "below_threshold_zone_count": below_threshold_zone_count,
                "dry_zone_hours_in_step": (
                    below_threshold_zone_count * STEP_MINUTES / 60
                ),
                **{f"zone_{zone}_before_percent": moisture_before[zone - 1]
                   for zone in (1, 2, 3)},
                **{f"zone_{zone}_measured_percent": measured[zone - 1]
                   for zone in (1, 2, 3)},
                **{f"zone_{zone}_after_percent": step.state.moisture_percent[zone - 1]
                   for zone in (1, 2, 3)},
            })

        for index, value in enumerate(moisture_before):
            if value < DRY_THRESHOLD_PERCENT:
                dry_minutes[index] += STEP_MINUTES
        irrigation_minutes += step.irrigation_minutes
        previous_valve_open = command["valve_open"]
        state = step.state

    return {
        "water_l": irrigation_minutes * FLOW_L_PER_MIN,
        "dry_zone_hours_total": sum(dry_minutes) / 60,
        "dry_hours_zone_1": dry_minutes[0] / 60,
        "dry_hours_zone_2": dry_minutes[1] / 60,
        "dry_hours_zone_3": dry_minutes[2] / 60,
    }


def paired_interval(differences: list[float]) -> tuple[float, float, float]:
    mean = fmean(differences)
    margin = T_975_DF_99 * stdev(differences) / (RUNS ** 0.5)
    return mean, mean - margin, mean + margin


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--csv", type=Path, help="Optional path for one row per paired seed"
    )
    parser.add_argument(
        "--steps-csv", type=Path,
        help="Optional path for every five-minute step of both modes and all seeds"
    )
    args = parser.parse_args()
    if args.csv and args.steps_csv and args.csv.resolve() == args.steps_csv.resolve():
        parser.error("--csv and --steps-csv must use different output files")

    rows = []
    with ExitStack() as stack:
        step_writer = None
        if args.steps_csv:
            step_output = stack.enter_context(
                args.steps_csv.open("w", newline="", encoding="utf-8")
            )
            step_writer = csv.DictWriter(step_output, fieldnames=STEP_CSV_FIELDS)
            step_writer.writeheader()
        for seed in range(FIRST_SEED, FIRST_SEED + RUNS):
            single = simulate("single", seed, step_writer)
            average = simulate("average", seed, step_writer)
            row = {"seed": seed}
            for metric in METRICS:
                row[f"single_{metric}"] = single[metric]
                row[f"average_{metric}"] = average[metric]
                row[f"average_minus_single_{metric}"] = average[metric] - single[metric]
            rows.append(row)

    print(f"Paired seeds: {FIRST_SEED}–{FIRST_SEED + RUNS - 1} (n={RUNS})")
    print("Difference is average strategy minus single strategy.")
    print("Metric                         Single mean ± SD   Average mean ± SD   Difference [95% CI]")
    for metric in METRICS:
        single_values = [row[f"single_{metric}"] for row in rows]
        average_values = [row[f"average_{metric}"] for row in rows]
        differences = [row[f"average_minus_single_{metric}"] for row in rows]
        difference, low, high = paired_interval(differences)
        print(
            f"{metric:30} {fmean(single_values):7.3f} ± {stdev(single_values):.3f}"
            f" {fmean(average_values):7.3f} ± {stdev(average_values):.3f}"
            f" {difference:9.3f} [{low:.3f}, {high:.3f}]"
        )

    if args.csv:
        with args.csv.open("w", newline="", encoding="utf-8") as output:
            writer = csv.DictWriter(output, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)
        print(f"Paired run results written to {args.csv}")
    if args.steps_csv:
        print(f"Per-step results written to {args.steps_csv}")


if __name__ == "__main__":
    main()
