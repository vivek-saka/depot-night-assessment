import csv
import tempfile
import unittest
from pathlib import Path

from src.depot_night import load_tasks, classify_tasks, calculate_timings, run

ROOT = Path(__file__).resolve().parents[1]


class DepotNightTests(unittest.TestCase):
    def test_example_parts_one_to_three_match_reference(self):
        data = ROOT / "examples" / "input"
        out = Path(tempfile.mkdtemp())
        run(data, out)
        for name in ("part1_checks.csv", "part2_status.csv", "part3_timing.csv"):
            with (out / name).open(newline="") as a, (ROOT / "examples" / "expected_output" / name).open(newline="") as b:
                self.assertEqual(list(csv.reader(a)), list(csv.reader(b)), name)

    def test_cycle_and_blocked_propagation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "tasks.csv"
            path.write_text(
                "task_id,duration_min,needs,depends_on\n"
                "A,5,charger,B\nB,5,charger,A\nC,3,charger,A\nD,2,charger,\n",
                encoding="utf-8")
            tasks, issues = load_tasks(path)
            statuses = classify_tasks(tasks, issues)
            self.assertEqual(statuses, {"A": "CYCLE", "B": "CYCLE", "C": "BLOCKED", "D": "RUNNABLE"})
            self.assertEqual([r["task_id"] for r in calculate_timings(tasks, statuses)], ["D"])

    def test_first_duplicate_definition_remains_usable(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "tasks.csv"
            path.write_text(
                "task_id,duration_min,needs,depends_on\nA,5,charger,\nA,8,charger,\n",
                encoding="utf-8")
            tasks, issues = load_tasks(path)
            statuses = classify_tasks(tasks, issues)
            self.assertEqual(issues["A"], "DUPLICATE")
            self.assertEqual(tasks[0].duration, 5)
            self.assertEqual(statuses["A"], "RUNNABLE")

    def test_full_dataset_generates_required_rows(self):
        out = Path(tempfile.mkdtemp())
        summary = run(ROOT / "data", out)
        self.assertEqual(summary["task_count"], 700)
        self.assertEqual(summary["scenario_count"], 3)
        with (out / "part4_schedule.csv").open(newline="") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(len(rows), summary["runnable_count"] * 3)
        self.assertEqual({r["scenario"] for r in rows}, {"NORMAL", "BAY_FAULT", "BAY_CLOSED"})

        tasks, issues = load_tasks(ROOT / "data" / "tasks.csv")
        statuses = classify_tasks(tasks, issues)
        runnable = {t.task_id: t for t in tasks if statuses[t.task_id] == "RUNNABLE"}
        with (ROOT / "data" / "bays.csv").open(newline="") as handle:
            bays = {r["bay_id"]: r["type"] for r in csv.DictReader(handle)}
        with (ROOT / "data" / "scenarios.csv").open(newline="") as handle:
            scenarios = {r["scenario"]: r for r in csv.DictReader(handle)}
        for scenario_name, scenario in scenarios.items():
            plan = [r for r in rows if r["scenario"] == scenario_name]
            self.assertEqual({r["task_id"] for r in plan}, set(runnable))
            self.assertEqual(len(plan), len(runnable))
            finish = {}
            bay_end = {}
            for row in sorted(plan, key=lambda x: (int(x["start_min"]), x["task_id"])):
                task = runnable[row["task_id"]]
                start = int(row["start_min"])
                end = start + int(task.duration)
                self.assertEqual(bays[row["bay_id"]], task.needs)
                self.assertGreaterEqual(start, max((finish[d] for d in task.dependencies if d in finish), default=0))
                self.assertGreaterEqual(start, bay_end.get(row["bay_id"], 0))
                if row["bay_id"] == scenario["unavailable_bay"] and scenario["from_min"]:
                    self.assertLessEqual(end, int(scenario["from_min"]))
                finish[row["task_id"]] = end
                bay_end[row["bay_id"]] = end


if __name__ == "__main__":
    unittest.main()
