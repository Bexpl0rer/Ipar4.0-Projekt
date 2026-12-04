import csv
from io import StringIO
import unittest
from unittest.mock import patch

from analyze_strategies import STEP_CSV_FIELDS, simulate
from soil_model import SIMULATION_MINUTES, STEP_MINUTES, SoilState


class StrategyTraceTests(unittest.TestCase):
    def test_each_mode_writes_every_five_minute_step(self):
        expected_count = SIMULATION_MINUTES // STEP_MINUTES
        for mode in ("single", "average"):
            with self.subTest(mode=mode):
                output = StringIO()
                writer = csv.DictWriter(output, fieldnames=STEP_CSV_FIELDS)
                writer.writeheader()
                summary = simulate(mode, 42, writer)

                output.seek(0)
                rows = list(csv.DictReader(output))
                self.assertEqual(len(rows), expected_count)
                self.assertEqual([int(row["minute"]) for row in rows],
                                 list(range(0, SIMULATION_MINUTES, STEP_MINUTES)))
                self.assertTrue(all(row["mode"] == mode for row in rows))
                self.assertEqual(int(rows[0]["minute_after_step"]), STEP_MINUTES)
                self.assertEqual(int(rows[-1]["minute_after_step"]), SIMULATION_MINUTES)

                water_l = sum(float(row["applied_water_l"]) for row in rows)
                self.assertAlmostEqual(summary["water_l"], water_l)
                dry_zone_hours = 0.0
                for row in rows:
                    below_count = sum(
                        float(row[f"zone_{zone}_before_percent"]) < 40.0
                        for zone in (1, 2, 3)
                    )
                    self.assertEqual(int(row["below_threshold_zone_count"]), below_count)
                    expected_step_hours = below_count * STEP_MINUTES / 60
                    self.assertAlmostEqual(
                        float(row["dry_zone_hours_in_step"]), expected_step_hours
                    )
                    dry_zone_hours += expected_step_hours

                per_zone_hours = []
                for zone in (1, 2, 3):
                    dry_hours = sum(
                        STEP_MINUTES / 60
                        for row in rows
                        if float(row[f"zone_{zone}_before_percent"]) < 40.0
                    )
                    per_zone_hours.append(dry_hours)
                self.assertAlmostEqual(summary["dry_zone_hours_total"], dry_zone_hours)
                self.assertAlmostEqual(summary["dry_zone_hours_total"], sum(per_zone_hours))
                self.assertEqual(set(summary), {"water_l", "dry_zone_hours_total"})

    def test_total_dry_time_adds_all_three_zones(self):
        initially_dry = SoilState(water_mm=(11.0, 11.0, 11.0))
        output = StringIO()
        writer = csv.DictWriter(output, fieldnames=STEP_CSV_FIELDS)
        writer.writeheader()
        with patch("analyze_strategies.SoilState", return_value=initially_dry):
            summary = simulate("single", 42, writer)

        output.seek(0)
        rows = list(csv.DictReader(output))
        per_zone_hours = [
            sum(
                STEP_MINUTES / 60
                for row in rows
                if float(row[f"zone_{zone}_before_percent"]) < 40.0
            )
            for zone in (1, 2, 3)
        ]
        expected = sum(per_zone_hours)
        self.assertAlmostEqual(summary["dry_zone_hours_total"], expected)
        self.assertGreater(summary["dry_zone_hours_total"], max(per_zone_hours))


if __name__ == "__main__":
    unittest.main()
