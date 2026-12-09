# Engineering notes

## Part 1 — validation

The first occurrence of each non-empty `task_id` is the canonical definition. The duplicate count is still retained so the canonical row can be labelled `DUPLICATE` when no higher-priority issue applies. Issue precedence follows the brief exactly: `BAD_DURATION`, `SELF_DEPENDENCY`, `UNKNOWN_DEPENDENCY`, `DUPLICATE`, then `OK`. A duplicate alone does not make the task unusable in Part 2. Durations must be positive base-10 whole numbers.

Dependencies are separated by `|`. An empty field means no dependencies. Unknown references are checked against all distinct task IDs, including IDs whose canonical row has another validation issue.

## Part 2 — graph classification

The dependency graph is directed from a task to its prerequisites. `INVALID` is reserved for the three fundamental data issues listed in the brief; `DUPLICATE` remains usable. Tarjan's strongly connected components algorithm identifies cycle members among otherwise valid tasks. A component is cyclic when it has more than one node, or when a single node has a self-loop. The reverse dependency edges are then traversed from invalid and cyclic nodes to mark every downstream dependent `BLOCKED`. Remaining tasks are `RUNNABLE`.

## Part 3 — unlimited-bay timing

Only `RUNNABLE` tasks are included. A deterministic Kahn topological sort gives a forward pass:

- `ES(task) = max(EF(prerequisite))`, or zero when there are no runnable prerequisites.
- `EF(task) = ES(task) + duration(task)`.

The project finish is the maximum earliest finish. A reverse topological pass calculates latest finish as the minimum latest start of successors (or project finish for a sink), and latest start as latest finish minus duration. Slack is `LS - ES`; `critical` is 1 exactly when slack is zero.

## Part 4 — real depot scheduling

The implementation uses deterministic least-slack-first list scheduling. The priority queue orders ready tasks by (1) earlier dependency release, (2) lower unlimited-bay slack, (3) longer duration, and (4) task ID. A task becomes ready only after all its runnable prerequisites have been placed. Its release time is the maximum finish time of those prerequisites. Among compatible bays, it chooses the bay with the earliest next-free time, breaking ties by bay ID.

Each bay calendar is append-only: a new task starts no earlier than both its dependency release time and that bay's previous finish time. This makes same-bay overlap impossible. For the scenario's unavailable bay, a task is accepted only if its end time is less than or equal to `from_min`; no task is moved to or beyond the outage boundary on that bay. The algorithm emits exactly one row per runnable task per scenario or fails loudly if no feasible bay exists.

This is a heuristic, not a proof of globally optimal makespan. It is intentionally simple, deterministic, and fast. The assignment problem with precedence constraints and parallel machine resources is combinatorial; a production optimizer could compare several heuristics or use constraint programming for high-value schedules.

## Complexity and measurement

For `V` distinct tasks and `E` dependency edges, validation is `O(V + E)` apart from input parsing. Tarjan SCC and status propagation are `O(V + E)`. Topological timing is `O((V + E) log V)` here because a heap is used for deterministic ordering. The scheduling queue is `O(V log V)` and each task checks the fixed set of bays, giving `O(V log V + V*B)` where `B` is the number of bays. The supplied depot has 13 bays, so `B` is small and fixed. CSV output is linear in the number of emitted rows.

`make benchmark` generates deterministic synthetic DAGs at 700, 2,500 and 5,000 tasks, with mixed task types and a dependency edge on every fifth task. The printed measurements are machine-dependent; record the actual output from the machine used for the final submission rather than copying example numbers into this note. The benchmark is a controlled scaling check, not a claim that every real depot workload has the same shape.

## Production questions

### 1. Charger failure without a manual report

Instrument each charger with heartbeat, power-draw, connector-state, and charging-progress telemetry. The task service compares observed charging progress with the expected profile and raises an alert when heartbeats stop or measured power/progress remains outside a tolerance window. Mark the running task `INTERRUPTED` or `FAILED`, preserve its partial execution and event history, quarantine the bay until health checks pass, and re-plan the unfinished work on a compatible healthy bay. Tasks depending on the failed task remain blocked until the prerequisite is successfully retried or an authorized supervisor records a safe completion/override. Use idempotent task transitions so duplicate telemetry cannot create duplicate work.

### 2. Two supervisors editing simultaneously

Use optimistic concurrency on a versioned schedule: each edit includes the version it was based on, and the update succeeds only if that version is still current. Commit bay reservations in a database transaction with a database-enforced no-overlap constraint for a bay and time range (or an equivalent locked reservation table). If another supervisor has committed first, reject the stale edit and return the latest plan for reconciliation. Use idempotency keys for retry-safe commands. Application-level checks alone are insufficient because two requests can pass them concurrently.

### 3. First bottleneck and scaling

For this implementation, graph passes are linear or near-linear; the scheduling queue and per-task compatible-bay checks are the likely first growing cost. The bay count is small and fixed in the supplied format. `make benchmark` measures end-to-end runs at three input sizes. Explain the observed shape using the recorded measurements and workload characteristics. For 600 depots, partition work by depot, run independent planning jobs in parallel, cache unchanged graph segments where safe, and publish a new plan atomically after validation.

### 4. Heuristic limitation

Earliest-release-first with least-slack tie-breaking is a local priority rule, not a global optimizer. It can perform poorly when a locally urgent task consumes a scarce compatible bay for a long time while several shorter tasks with slightly more slack would otherwise unlock more downstream work. It also does not backfill idle gaps in a bay calendar. A stronger version could compare several deterministic priority rules, add gap insertion, and select the best valid makespan; an exact or constraint-programming optimizer could be reserved for small/high-value depots.

## Production architecture

See `docs/architecture.png`. The proposed design separates ingestion and validation, dependency/timing analysis, per-depot scheduling workers, persistent versioned plans, and a supervisor API/UI. Telemetry feeds failure detection and triggers re-planning. Depot-level partitioning allows independent work across 600 depots.
