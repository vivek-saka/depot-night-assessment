# Depot Night — Software Engineering Assessment

A standard-library Python implementation of the Depot Night task validation, dependency analysis, unlimited-bay timing, and depot scheduling assessment.

## Requirements

- Python 3.10 or newer
- GNU Make (or an equivalent `make` implementation)
- No third-party Python packages and no paid services

## Run

From the repository root:

```bash
make run DATA=./data OUT=./out
```

The command creates these files in `out/`:

| File | Columns |
|---|---|
| `part1_checks.csv` | `task_id, issue` |
| `part2_status.csv` | `task_id, status` |
| `part3_timing.csv` | `task_id, earliest_start, earliest_finish, slack, critical` |
| `part4_schedule.csv` | `scenario, task_id, bay_id, start_min` |

Run tests:

```bash
make test
```

Run the reproducible synthetic scaling benchmark:

```bash
make benchmark
```

## Implementation overview

1. **Validation:** preserves the first row as the task definition, counts duplicate IDs, parses pipe-delimited dependencies, and reports the first issue in the assessment's stated priority order.
2. **Status analysis:** marks fundamental data errors as `INVALID`, uses Tarjan strongly connected components to find cycles among otherwise valid tasks, and propagates `BLOCKED` status to downstream dependents.
3. **Unlimited-bay timing:** uses a topological forward pass for earliest times and a reverse pass for latest times and slack.
4. **Depot scheduling:** uses a deterministic earliest-release-first, least-slack-second list scheduler. A task enters the ready queue after all runnable dependencies have been scheduled. It is assigned to the compatible bay with the earliest next-free time. Each bay has an append-only calendar, so bay overlaps are prevented. The known outage is enforced as a hard cutoff: a task on the unavailable bay must finish at or before `from_min`.

## Repository layout

- `src/depot_night.py` — implementation and CLI
- `data/` — supplied assessment input data
- `tests/` — reference-example, edge-case, full-input, and scaling tests
- `examples/` — supplied small example inputs and reference outputs
- `docs/architecture.png` — production architecture diagram
- `NOTES.md` — design decisions, limitations, and production questions
- `AI_USAGE.md` — AI-use declaration

All supplied assessment data is synthetic. Keep this repository private and share it only as instructed by the recruiting team.

## Private GitHub submission

Create a **private** GitHub repository, then from this folder run:

```bash
git init
git add .gitignore data examples Makefile src/__init__.py
git commit -m "Add project scaffold and input fixtures"
git add src/depot_night.py
git commit -m "Implement validation graph timing and scheduling"
git add tests out docs README.md NOTES.md AI_USAGE.md
git commit -m "Add tests documentation architecture and outputs"
git branch -M main
git remote add origin YOUR_PRIVATE_REPOSITORY_URL
git push -u origin main
```

Use your own configured Git identity. In GitHub, invite `everdrive-admin` as a collaborator. Do not make this repository public. Reply to the assessment email with the private repository URL and your demonstration video URL.
