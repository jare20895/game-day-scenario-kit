# Validation

Latest run 2026-12-03 on Linux with Python 3.13.18, PyYAML 6.0.4, pytest 9.2.0, and ruff 0.17.6. Tests and lint ran with the release command (`python3 -m venv .venv && . .venv/bin/activate && pip install -q -e ".[dev]" && pytest -q && ruff check src tests`) in a fresh copy of the project. CLI checks ran from a separate fresh virtualenv with a non-editable `pip install .`. Earlier runs (before 2026-12-03) used Python 3.12 and PyYAML 6.0.3. The scenarios are synthetic.

## Commands Run

```bash
pytest -q
ruff check src tests
ruff format --check src tests

game-day-scenario-kit validate examples/scenarios/dependency-timeout.yaml        # exit 0
game-day-scenario-kit validate examples/scenarios/no-abort-criteria.yaml         # exit 1
game-day-scenario-kit validate examples/scenarios/blank-template.yaml --fail-on never
game-day-scenario-kit render examples/scenarios/dependency-timeout.yaml          # run sheet
game-day-scenario-kit render examples/scenarios/blank-template.yaml              # exit 2, refused
game-day-scenario-kit observation-log examples/scenarios/no-abort-criteria.yaml  # exit 2, refused
game-day-scenario-kit render examples/scenarios/dependency-timeout.yaml --out /nonexistent/x.md  # exit 2
game-day-scenario-kit render examples/scenarios/zone-loss.yaml --audience participant
game-day-scenario-kit observation-log examples/scenarios/zone-loss.yaml
game-day-scenario-kit --version
```

## Input Used

- `examples/scenarios/dependency-timeout.yaml`: checkout and a slow fraud check. Three steady-state metrics with sources, a staging-canary blast radius, 15 minutes, three abort criteria, and four named roles.
- `examples/scenarios/zone-loss.yaml`: losing a staging zone for 20 minutes.
- `examples/scenarios/cache-flush.yaml`, `database-failover.yaml`, `bad-deploy.yaml`: added 2026-11-24 to reach the plan's five example scenarios.
- `examples/scenarios/no-abort-criteria.yaml`: the dependency timeout scenario with `abort_criteria` removed.
- `examples/scenarios/blank-template.yaml`: every field is `TODO`.

## Update 2026-12-03: pre-release fixes

An audit before the public release found these defects, each reproduced first and now covered by a regression test:

- `duration_min: .inf` crashed `validate` with an `OverflowError` traceback. Text (`"15 minutes"`), fractions (`15.5`), and `true` were silently read as 0 or 1. Each is now the error `duration_min must be a whole number of minutes, not '...'`.
- `duration_min` of 1 or 2 rendered a timeline that removed the fault before it was injected at minute 2. It is now an error.
- An empty role (`injector:`) was read as the text `None`, so the scenario validated and the run sheet named `None` as the injector. An empty abort criterion (`-`) counted as a criterion called `None`. A title, role, or fault field of only spaces passed the presence checks. All now count as missing.
- `expected: 0` was reported as "no expected value".
- An empty `source:` rendered `None` in the run sheet's "Read from" column; it now says `not given`.
- `max_customers: 0` was never printed; the run sheet now prints `Maximum customers affected: 0.` whenever the field is set, which changes the last line of `examples/expected-report.md`.
- Placeholder detection was case-sensitive, so `Lorem ipsum`, `todo`, and `Fixme` passed. `TODO`, `FIXME`, and `lorem` now match in any case.
- A `|` in a metric, expected value, source, or fault description added a column to the Markdown tables, and a line break in a title or abort criterion split the heading or list item. Values are now written on one line with `|` escaped in table cells.
- `observation-log` printed a log for a scenario with errors and exited 0, against the README's "0: valid". It now refuses with exit 2, like `render`.
- `--out` to a missing directory crashed with a `FileNotFoundError` traceback and exit 1. It now prints `cannot write output` and exits 2.
- A section of the wrong shape (for example `abort_criteria: stop now` or `roles: [a]`) produced only the generic "missing" errors. It now also names the section and the expected shape.

```
$ python3 -m venv .venv && . .venv/bin/activate && pip install -q -e ".[dev]" && pytest -q && ruff check src tests
..........................................                               [100%]
42 passed in 0.43s
All checks passed!
$ ruff format --check src tests
7 files already formatted
$ game-day-scenario-kit observation-log examples/scenarios/no-abort-criteria.yaml; echo "exit=$?"
game-day-scenario-kit: scenario is not ready (1 error(s), first: no abort criteria: say what observation stops the experiment, and who stops it); run `validate` to see them all
exit=2
$ game-day-scenario-kit validate inf.yaml; echo "exit=$?"      # dependency-timeout.yaml with duration_min: .inf
# Scenario check: Checkout survives a slow fraud check

- Errors: 1
- Warnings: 0

- error: duration_min must be a whole number of minutes, not 'inf'
exit=1
$ game-day-scenario-kit render examples/scenarios/dependency-timeout.yaml --out /nonexistent/x.md; echo "exit=$?"
game-day-scenario-kit: /nonexistent/x.md: cannot write output ([Errno 2] No such file or directory: '/nonexistent/x.md')
exit=2
$ game-day-scenario-kit render examples/scenarios/dependency-timeout.yaml | diff - examples/expected-report.md && echo golden-match
golden-match
```

All seven example files gave the same exit codes as before (five realistic examples 0, `no-abort-criteria.yaml` and `blank-template.yaml` 1), and the blank template still reports 14 placeholder errors.

## Update 2026-11-24: three more example scenarios

```
$ for f in cache-flush database-failover bad-deploy; do PYTHONPATH=src python3 -m game_day_scenario_kit validate examples/scenarios/$f.yaml; echo "exit=$?"; done
# Scenario check: Catalog API survives a full cache flush
- Errors: 0
- Warnings: 0
No problems found.
exit=0
# Scenario check: Orders service rides through a database failover
...No problems found.
exit=0
# Scenario check: Canary analysis rolls back a bad deploy
...No problems found.
exit=0
$ .venv/bin/pytest -q
18 passed in 0.09s
$ ruff check . && ruff format --check .
All checks passed!
15 files already formatted
```

The new parametrized test `test_all_five_example_scenarios_validate_cleanly_and_render` checks that each of the five realistic examples has no errors or warnings and renders both the run sheet and the participant brief.

## Output Produced

### Tests and lint

- `pytest -q`: `42 passed in 0.43s` (2026-12-03; the first run had 13 tests, and 18 after 2026-11-24)
- `ruff check src tests`: `All checks passed!`
- `ruff format --check src tests`: formatted.

### Validation without abort criteria (exit 1)

```
# Scenario check: Checkout survives a slow fraud check
- Errors: 1
- error: no abort criteria: say what observation stops the experiment, and who stops it
```

### Validation of the real examples

`dependency-timeout.yaml` and `zone-loss.yaml`: `No problems found.` (exit 0).

### Blank template

Fourteen placeholder errors, one per field (for example `placeholder text in title`, `placeholder text in steady_state[1].metric`, `placeholder text in roles.facilitator`). The `render` command refuses it with exit 2.

### Run sheet (`examples/expected-report.md`)

The dependency timeout run sheet has the hypothesis, the four roles, the steady-state table with sources, the abort criteria, a timeline (minute 0 confirm, minute 2 inject, minute 15 remove, minute 20 hot wash), and the blast radius with `Maximum customers affected: 0.`. The fresh-install output matched the golden file exactly.

### Participant brief (zone loss)

Starts with `# Game day: Staging survives ...` and contains no fault description, as tested.

## Why This Demonstrates Correct Behavior

- The missing-abort-criteria error is the one the plan asked to show, and it is the only error on that file.
- Every error on the blank template names its field, so a reader sees all 14 placeholders instead of the first one.
- A missing source is a warning and not an error, so a plan can run before every dashboard link exists; that is a judgement, recorded in the README table.
- The run sheet's timeline uses `duration_min` (15) for removal and adds five minutes for the hot wash.
- The participant brief omits the fault description (test `test_renders_from_the_same_scenario`) but keeps the hypothesis, which is the trade-off recorded in `issues.md`.
- `render` and `observation-log` refuse an invalid scenario with exit 2, so a run sheet with no abort criteria cannot be printed.

## Not Verified

- Whether the scenarios are good experiments; the kit checks completeness, not judgement.
- Running any of these experiments against a real system.
- Hot-wash templates beyond the timeline row.
