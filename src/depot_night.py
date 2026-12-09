#!/usr/bin/env python3
"""Depot Night assessment implementation.

Reads the assessment CSV inputs and produces the four required result files.
Only Python's standard library is used.
"""
from __future__ import annotations

import argparse
import csv
import heapq
import sys
import time
from collections import defaultdict, deque
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Set, Tuple


@dataclass(frozen=True)
class Task:
    task_id: str
    duration: Optional[int]
    needs: str
    dependencies: Tuple[str, ...]


def read_csv(path: Path) -> List[dict]:
    with path.open("r", newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def parse_dependencies(value: Optional[str]) -> Tuple[str, ...]:
    if not value:
        return ()
    # The brief's data uses | as the dependency delimiter.
    return tuple(part.strip() for part in value.split("|") if part.strip())


def load_tasks(path: Path) -> Tuple[List[Task], Dict[str, str]]:
    """Return first-definition tasks and Part 1 issue per distinct task id."""
    rows = read_csv(path)
    first_rows: Dict[str, dict] = {}
    counts: Dict[str, int] = defaultdict(int)
    for row in rows:
        task_id = (row.get("task_id") or "").strip()
        if not task_id:
            # No task_id cannot be represented in the required output format.
            continue
        counts[task_id] += 1
        first_rows.setdefault(task_id, row)

    known_ids = set(first_rows)
    tasks: List[Task] = []
    issues: Dict[str, str] = {}
    for task_id, row in first_rows.items():
        raw_duration = (row.get("duration_min") or "").strip()
        duration: Optional[int]
        try:
            # Reject decimal notation, signs and whitespace-only values; whole positive integer only.
            if not raw_duration or not raw_duration.isdigit():
                raise ValueError
            duration = int(raw_duration)
            if duration <= 0:
                raise ValueError
            duration_issue = False
        except ValueError:
            duration = None
            duration_issue = True

        needs = (row.get("needs") or "").strip()
        deps = parse_dependencies(row.get("depends_on"))
        if duration_issue:
            issue = "BAD_DURATION"
        elif task_id in deps:
            issue = "SELF_DEPENDENCY"
        elif any(dep not in known_ids for dep in deps):
            issue = "UNKNOWN_DEPENDENCY"
        elif counts[task_id] > 1:
            issue = "DUPLICATE"
        else:
            issue = "OK"
        issues[task_id] = issue
        tasks.append(Task(task_id, duration, needs, deps))
    return tasks, issues


def classify_tasks(tasks: List[Task], issues: Dict[str, str]) -> Dict[str, str]:
    """Classify tasks using valid-task dependency graph and iterative SCC detection."""
    by_id = {t.task_id: t for t in tasks}
    invalid = {tid for tid, issue in issues.items()
               if issue in {"BAD_DURATION", "SELF_DEPENDENCY", "UNKNOWN_DEPENDENCY"}}
    valid = set(by_id) - invalid

    # Tarjan SCC, following edges from a task to its prerequisites.
    # Raise the recursion limit for long dependency chains (e.g. 5,000 tasks).
    sys.setrecursionlimit(max(sys.getrecursionlimit(), len(tasks) * 3 + 100))
    index = 0
    stack: List[str] = []
    on_stack: Set[str] = set()
    indices: Dict[str, int] = {}
    low: Dict[str, int] = {}
    cycle_nodes: Set[str] = set()

    def strongconnect(v: str) -> None:
        nonlocal index
        indices[v] = low[v] = index
        index += 1
        stack.append(v)
        on_stack.add(v)
        for w in by_id[v].dependencies:
            if w not in valid:
                continue
            if w not in indices:
                strongconnect(w)
                low[v] = min(low[v], low[w])
            elif w in on_stack:
                low[v] = min(low[v], indices[w])
        if low[v] == indices[v]:
            component = []
            while True:
                w = stack.pop()
                on_stack.remove(w)
                component.append(w)
                if w == v:
                    break
            if len(component) > 1:
                cycle_nodes.update(component)
            elif component and component[0] in by_id[component[0]].dependencies:
                cycle_nodes.add(component[0])

    for tid in valid:
        if tid not in indices:
            strongconnect(tid)

    # Any task transitively depending on invalid/cyclic/blocked work is blocked.
    status: Dict[str, str] = {tid: "INVALID" for tid in invalid}
    status.update({tid: "CYCLE" for tid in cycle_nodes})
    dependents: Dict[str, List[str]] = defaultdict(list)
    unresolved: Dict[str, int] = {}
    for t in tasks:
        for dep in t.dependencies:
            if dep in by_id:
                dependents[dep].append(t.task_id)
        unresolved[t.task_id] = len(t.dependencies)

    # Propagate from invalid and cyclic nodes along reverse dependency edges.
    queue = deque(list(invalid | cycle_nodes))
    blocked: Set[str] = set()
    while queue:
        bad = queue.popleft()
        for child in dependents[bad]:
            if child in invalid or child in cycle_nodes or child in blocked:
                continue
            blocked.add(child)
            queue.append(child)
    for tid in blocked:
        status[tid] = "BLOCKED"
    for tid in by_id:
        status.setdefault(tid, "RUNNABLE")
    return status


def runnable_graph(tasks: List[Task], statuses: Dict[str, str]):
    runnable = {t.task_id: t for t in tasks if statuses[t.task_id] == "RUNNABLE"}
    indegree = {tid: 0 for tid in runnable}
    children: Dict[str, List[str]] = defaultdict(list)
    for tid, task in runnable.items():
        for dep in task.dependencies:
            if dep in runnable:
                indegree[tid] += 1
                children[dep].append(tid)
    return runnable, indegree, children


def calculate_timings(tasks: List[Task], statuses: Dict[str, str]) -> List[dict]:
    runnable, indegree, children = runnable_graph(tasks, statuses)
    ready = [tid for tid, degree in indegree.items() if degree == 0]
    heapq.heapify(ready)
    topo: List[str] = []
    earliest_start: Dict[str, int] = {}
    earliest_finish: Dict[str, int] = {}
    while ready:
        tid = heapq.heappop(ready)
        task = runnable[tid]
        start = max((earliest_finish[d] for d in task.dependencies if d in runnable), default=0)
        earliest_start[tid] = start
        earliest_finish[tid] = start + int(task.duration)
        topo.append(tid)
        for child in children[tid]:
            indegree[child] -= 1
            if indegree[child] == 0:
                heapq.heappush(ready, child)
    if len(topo) != len(runnable):
        raise ValueError("Internal error: RUNNABLE graph contains a cycle")

    project_finish = max(earliest_finish.values(), default=0)
    latest_start: Dict[str, int] = {}
    latest_finish: Dict[str, int] = {}
    for tid in reversed(topo):
        successors = children[tid]
        lf = min((latest_start[s] for s in successors), default=project_finish)
        latest_finish[tid] = lf
        latest_start[tid] = lf - int(runnable[tid].duration)

    result = []
    for tid in sorted(runnable):
        slack = latest_start[tid] - earliest_start[tid]
        result.append({"task_id": tid, "earliest_start": earliest_start[tid],
                       "earliest_finish": earliest_finish[tid], "slack": slack,
                       "critical": 1 if slack == 0 else 0})
    return result


def schedule_one_scenario(tasks: List[Task], statuses: Dict[str, str], bays: List[dict],
                          scenario: dict, timings: List[dict]) -> List[dict]:
    """Greedy list scheduler with critical-path priority and sequential bay calendars.

    Each bay calendar is append-only, so finding its next slot is O(1). The task
    priority is least-slack-first, then longest duration, then stable task ID.
    """
    runnable, indegree, children = runnable_graph(tasks, statuses)
    bay_types: Dict[str, str] = {r["bay_id"].strip(): r["type"].strip() for r in bays}
    scenario_name = scenario["scenario"].strip()
    unavailable_bay = (scenario.get("unavailable_bay") or "").strip()
    raw_from = (scenario.get("from_min") or "").strip()
    unavailable_from = int(raw_from) if raw_from else None
    timing_by_id = {r["task_id"]: r for r in timings}

    # The next free minute on each bay. A bay is never double-booked.
    bay_free: Dict[str, int] = {bay_id: 0 for bay_id in bay_types}
    finish: Dict[str, int] = {}
    ready: List[Tuple[int, int, int, str]] = []

    def push_if_ready(tid: str) -> None:
        release = max((finish[d] for d in runnable[tid].dependencies if d in finish), default=0)
        slack = int(timing_by_id[tid]["slack"])
        duration = int(runnable[tid].duration)
        heapq.heappush(ready, (release, slack, -duration, tid))

    for tid, degree in indegree.items():
        if degree == 0:
            push_if_ready(tid)

    result: List[dict] = []
    while ready:
        _, _, _, tid = heapq.heappop(ready)
        task = runnable[tid]
        release = max((finish[d] for d in task.dependencies if d in finish), default=0)
        duration = int(task.duration)
        choices = []
        for bay_id, bay_type in bay_types.items():
            if bay_type != task.needs:
                continue
            start = max(release, bay_free[bay_id])
            end = start + duration
            cutoff = unavailable_from if bay_id == unavailable_bay else None
            if cutoff is not None and end > cutoff:
                continue
            choices.append((start, bay_id, end))
        if not choices:
            raise ValueError(f"No compatible feasible bay for task {tid} in {scenario_name}")
        start, bay_id, end = min(choices)
        bay_free[bay_id] = end
        finish[tid] = end
        result.append({"scenario": scenario_name, "task_id": tid,
                       "bay_id": bay_id, "start_min": start})

        for child in children[tid]:
            indegree[child] -= 1
            if indegree[child] == 0:
                push_if_ready(child)

    if len(finish) != len(runnable):
        raise ValueError(f"Not all RUNNABLE tasks were scheduled in {scenario_name}")
    result.sort(key=lambda r: (r["start_min"], r["bay_id"], r["task_id"]))
    return result


def write_csv(path: Path, columns: List[str], rows: Iterable[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def run(data_dir: Path, out_dir: Path) -> dict:
    started = time.perf_counter()
    tasks, issues = load_tasks(data_dir / "tasks.csv")
    statuses = classify_tasks(tasks, issues)
    timings = calculate_timings(tasks, statuses)
    bays = read_csv(data_dir / "bays.csv")
    scenarios = read_csv(data_dir / "scenarios.csv")
    schedules: List[dict] = []
    for scenario in scenarios:
        schedules.extend(schedule_one_scenario(tasks, statuses, bays, scenario, timings))

    write_csv(out_dir / "part1_checks.csv", ["task_id", "issue"],
              ({"task_id": tid, "issue": issues[tid]} for tid in sorted(issues)))
    write_csv(out_dir / "part2_status.csv", ["task_id", "status"],
              ({"task_id": tid, "status": statuses[tid]} for tid in sorted(statuses)))
    write_csv(out_dir / "part3_timing.csv",
              ["task_id", "earliest_start", "earliest_finish", "slack", "critical"], timings)
    write_csv(out_dir / "part4_schedule.csv", ["scenario", "task_id", "bay_id", "start_min"], schedules)
    return {"task_count": len(tasks), "runnable_count": sum(s == "RUNNABLE" for s in statuses.values()),
            "scenario_count": len(scenarios), "schedule_rows": len(schedules),
            "elapsed_seconds": time.perf_counter() - started}


def main() -> None:
    parser = argparse.ArgumentParser(description="Depot Night task validation and scheduling")
    parser.add_argument("--data", default="./data", type=Path)
    parser.add_argument("--out", default="./out", type=Path)
    args = parser.parse_args()
    summary = run(args.data, args.out)
    print("Depot Night completed:")
    for key, value in summary.items():
        print(f"  {key}: {value}")


if __name__ == "__main__":
    main()
