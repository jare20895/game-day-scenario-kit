# game-day-scenario-kit

`game-day-scenario-kit` keeps game day and chaos experiment plans honest. A scenario file states the hypothesis, the steady state that defines healthy, the injected fault, the blast radius, the abort criteria, and who has each role. The kit validates that file, refuses to render anything if a required part is missing or still a placeholder, and renders a facilitator run sheet, a participant brief, and a blank observation log from the same source.

## Safe Public Boundary

Reads and writes local YAML and Markdown only. The kit never injects a fault, never connects to a system, never pages anyone, and never changes alerting. Scenarios are for planning and record-keeping; running the experiment is up to the team. The example scenarios are synthetic.

## Install

```bash
pip install .
# or, for development
pip install -e ".[dev]"
```

Requires Python 3.11+ and PyYAML. The plan asked for standard library only; scenarios are YAML, so PyYAML is used.

## Scenario

```yaml
title: Checkout survives a slow fraud check
hypothesis: When fraud-check responds in two seconds, checkout queues orders and confirms them later.
steady_state:                       # what healthy means, before the fault starts
  - {metric: checkout success ratio, expected: "at least 0.99", source: "dashboard: Checkout / success"}
fault:
  kind: dependency-latency
  target: fraud-check
  description: add two seconds of latency to fraud-check responses for 15 minutes, on the staging canary only
blast_radius:
  scope: the staging canary; no production customers
  max_customers: 0
duration_min: 15
abort_criteria:                     # observations that stop the experiment
  - checkout success ratio drops below 0.95 for two minutes
roles:
  facilitator: Ana
  injector: Ben
  observer: Chris
  communications: Dee
```

## What is checked

| Check | Severity |
| --- | --- |
| No title or no hypothesis | error |
| No steady state, or a steady-state metric with no name or no expected value | error |
| Fault with no kind, target, or description | error |
| No blast radius scope | error |
| No abort criteria | error |
| No facilitator, injector, or observer | error |
| `duration_min` missing, not a whole number of minutes, or not above 2 (the run sheet injects the fault at minute 2) | error |
| `steady_state` or `abort_criteria` that is not a list, `fault`, `blast_radius` or `roles` that is not a mapping, or a steady-state entry that is not a mapping | error |
| Placeholder text (`TODO`, `FIXME`, `lorem` in any letter case, or `<`) in any of those fields, reported one field at a time | error |
| A steady-state metric with no source to read it from | warning |

A field that is empty, `null`, or only spaces counts as missing. The number `0` is a value, so `expected: 0` is accepted.

## Usage

```bash
game-day-scenario-kit validate SCENARIO.yaml [--format md|json] [--fail-on error|warning|never]
game-day-scenario-kit render SCENARIO.yaml [--audience facilitator|participant] [--out FILE]
game-day-scenario-kit observation-log SCENARIO.yaml [--out FILE]
```

`render` and `observation-log` both refuse a scenario that has any error.

Demo, from the project folder:

```bash
game-day-scenario-kit validate examples/scenarios/no-abort-criteria.yaml      # exit 1: no abort criteria
game-day-scenario-kit render examples/scenarios/dependency-timeout.yaml        # run sheet
game-day-scenario-kit render examples/scenarios/zone-loss.yaml --audience participant
game-day-scenario-kit observation-log examples/scenarios/zone-loss.yaml --out log.md
```

Run from source without installing:

```bash
PYTHONPATH=src python -m game_day_scenario_kit render examples/scenarios/dependency-timeout.yaml
```

Example scenarios in `examples/scenarios/` (all synthetic, all validate with no problems):

| File | Fault |
|------|-------|
| `dependency-timeout.yaml` | slow fraud-check dependency on the checkout canary |
| `zone-loss.yaml` | one staging availability zone drained |
| `cache-flush.yaml` | staging catalog cache flushed |
| `database-failover.yaml` | staging orders database failed over to its replica |
| `bad-deploy.yaml` | broken build deployed to one staging canary |

`no-abort-criteria.yaml` (invalid on purpose) and `blank-template.yaml` (fill-in template) are also there.

`examples/expected-report.md` is the run sheet for the dependency timeout example; a test checks it byte for byte.

## Outputs

- **Run sheet** (facilitator): hypothesis, roles, the steady-state table with where each metric is read, the abort criteria, a timeline with owners, and the blast radius (with `max_customers` when it is set, including 0). The timeline is fixed and counts from the start of the exercise: confirm at minute 0, inject at minute 2, remove at minute `duration_min`, hot wash five minutes later. So a fault that should run for 15 minutes needs `duration_min: 17`.
- **Participant brief**: what we expect, what we watch, how long, who can be affected, and how we stop. It does **not** include the fault description. It does include the hypothesis, which names the fault, so write hypotheses without fault details for blind exercises.
- **Observation log**: one row per steady-state metric, with expected and observed columns, and a row for anything unexpected.

Scenario text is written into Markdown as given, on one line: line breaks inside a value become spaces, and `|` inside a table cell is escaped so it does not add a column.

## Exit Codes

| Code | Meaning |
| --- | --- |
| 0 | `validate`: no errors (or `--fail-on never`). `render` / `observation-log`: output written. |
| 1 | `validate` found errors (or warnings with `--fail-on warning`). |
| 2 | Unreadable or invalid scenario file, `render` or `observation-log` refused because the scenario has errors, or the `--out` file cannot be written. |

## Non-goals

- Injecting faults or running experiments.
- Deciding what to test. The kit checks the plan's completeness, not its judgement.
- Recording results beyond the observation log.

## Development

```bash
pip install -e ".[dev]"
pytest -q
ruff check src tests
```

See [validation.md](validation.md) for the executed evidence, [issues.md](issues.md) for known defects, and [backlog.md](backlog.md) for planned work.
