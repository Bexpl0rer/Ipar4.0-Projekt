import csv
from io import StringIO
import unittest

from analyze_strategies import STEP_CSV_FIELDS, simulate
from soil_model import FLOW_L_PER_MIN, SIMULATION_MINUTES, STEP_MINUTES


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
                for zone in (1, 2, 3):
                    dry_hours = sum(
                        STEP_MINUTES / 60
                        for row in rows
                        if float(row[f"zone_{zone}_before_percent"]) < 40.0
                    )
                    self.assertAlmostEqual(summary[f"dry_hours_zone_{zone}"], dry_hours)


if __name__ == "__main__":
    unittest.main()
