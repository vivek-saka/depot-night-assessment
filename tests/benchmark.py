"""Reproducible synthetic scaling benchmark for 700, 2,500 and 5,000 tasks."""
import csv
import tempfile
import time
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.depot_night import run


def create_dataset(root: Path, count: int) -> Path:
    data = root / "data"
    data.mkdir()
    with (data / "tasks.csv").open("w", newline="") as f:
        w = csv.writer(f); w.writerow(["task_id", "duration_min", "needs", "depends_on"])
        kinds = ["charger", "workshop", "washbay"]
        for i in range(count):
            dependency = f"T{i-1:05d}" if i > 0 and i % 5 == 0 else ""
            w.writerow([f"T{i:05d}", 5 + (i % 17), kinds[i % 3], dependency])
    with (data / "bays.csv").open("w", newline="") as f:
        w = csv.writer(f); w.writerow(["bay_id", "type"])
        for kind, prefix, number in [("charger", "C", 7), ("workshop", "W", 3), ("washbay", "X", 3)]:
            for i in range(number): w.writerow([f"{prefix}{i+1}", kind])
    with (data / "scenarios.csv").open("w", newline="") as f:
        w = csv.writer(f); w.writerow(["scenario", "unavailable_bay", "from_min"])
        w.writerow(["NORMAL", "", ""])
        w.writerow(["BAY_FAULT", "C1", 600])
        w.writerow(["BAY_CLOSED", "C2", 0])
    return data


if __name__ == "__main__":
    print("tasks,seconds")
    for count in (700, 2500, 5000):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); data = create_dataset(root, count)
            start = time.perf_counter(); summary = run(data, root / "out")
            print(f"{count},{time.perf_counter()-start:.4f}")
