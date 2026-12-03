"""Load game day scenarios, validate them, and render run sheets, participant briefs, and observation logs."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

ROLES = ("facilitator", "injector", "observer", "communications")
PLACEHOLDER = ("TODO", "FIXME", "<", "lorem")
# Word markers match in any letter case ("Lorem ipsum", "todo"); "<" matches anywhere.
_PLACEHOLDER_RE = re.compile("|".join(re.escape(m) for m in PLACEHOLDER), re.IGNORECASE)
# Expected YAML type of each structured key, checked when the key is present.
_SHAPES = {
    "steady_state": (list, "a list"),
    "fault": (dict, "a mapping"),
    "blast_radius": (dict, "a mapping"),
    "abort_criteria": (list, "a list"),
    "roles": (dict, "a mapping"),
}
# The run sheet injects the fault at this minute, so the fault must be removed after it.
INJECT_MINUTE = 2


class ScenarioError(ValueError):
    pass


def _text(value: object) -> str:
    """A YAML scalar as stripped text; a missing or null value is empty, while 0 and false stay visible."""
    return "" if value is None else str(value).strip()


def _md(value: object) -> str:
    """User text on one Markdown line: line breaks and blank lines would split a heading, list item, or row."""
    return " ".join(_text(value).split())


def _cell(value: object) -> str:
    """User text inside a Markdown table cell, with pipes escaped so they do not add columns."""
    return _md(value).replace("|", "\\|")


def _duration(value: object) -> int | None:
    """Whole minutes, or None when the value is not a whole number (text, a fraction, true/false, infinity)."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value) if math.isfinite(value) and value.is_integer() else None
    if isinstance(value, str) and re.fullmatch(r"[+-]?\d+", value.strip()):
        return int(value)
    return None


@dataclass
class Scenario:
    title: str
    hypothesis: str
    steady_state: list[dict]
    fault: dict
    blast_radius: dict
    abort_criteria: list[str]
    roles: dict[str, str]
    duration_min: int
    raw: dict = field(repr=False, default_factory=dict)


def load(path: Path) -> Scenario:
    try:
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError) as exc:
        raise ScenarioError(f"{path}: cannot read scenario ({exc})") from exc
    except yaml.YAMLError as exc:
        raise ScenarioError(f"{path}: invalid YAML ({exc})") from exc
    if not isinstance(doc, dict):
        raise ScenarioError(f"{path}: expected a mapping")

    def mapping(key: str) -> dict:
        value = doc.get(key)
        return value if isinstance(value, dict) else {}

    def sequence(key: str) -> list:
        value = doc.get(key)
        return value if isinstance(value, list) else []

    return Scenario(
        title=_text(doc.get("title")),
        hypothesis=_text(doc.get("hypothesis")),
        steady_state=[m for m in sequence("steady_state") if isinstance(m, dict)],
        fault=mapping("fault"),
        blast_radius=mapping("blast_radius"),
        abort_criteria=[_text(x) for x in sequence("abort_criteria") if _text(x)],
        roles={str(k): _text(v) for k, v in mapping("roles").items()},
        duration_min=_duration(doc.get("duration_min")) or 0,
        raw=doc,
    )


def validate(s: Scenario) -> list[tuple[str, str]]:
    """(severity, message) pairs. Errors stop a game day from running; warnings should be fixed before it does."""
    problems: list[tuple[str, str]] = []
    for key, (kind, name) in _SHAPES.items():
        value = s.raw.get(key)
        if value is not None and not isinstance(value, kind):
            problems.append(("error", f"`{key}` must be {name}, not {type(value).__name__}"))
    raw_steady = s.raw.get("steady_state")
    if isinstance(raw_steady, list):
        for i, item in enumerate(raw_steady, start=1):
            if not isinstance(item, dict):
                problems.append(("error", f"steady state entry {i} must be a mapping with metric, expected, source"))
    if not s.title:
        problems.append(("error", "no title"))
    if not s.hypothesis:
        problems.append(("error", "no hypothesis: say what you expect the system to do under the fault"))
    if not s.steady_state:
        problems.append(("error", "undefined steady state: list the metrics that define healthy, with expected values"))
    for i, metric in enumerate(s.steady_state, start=1):
        name = _text(metric.get("metric")) or "?"
        if not _text(metric.get("metric")):
            problems.append(("error", f"steady state {i} has no metric name"))
        if not _text(metric.get("expected")):
            problems.append(("error", f"steady state {i} ({name}) has no expected value"))
        if not _text(metric.get("source")):
            problems.append(("warning", f"steady state {i} ({name}) names no source to read it from"))
    if not _text(s.fault.get("kind")) or not _text(s.fault.get("target")):
        problems.append(("error", "fault needs a `kind` and a `target`"))
    if not _text(s.fault.get("description")):
        problems.append(("error", "fault has no description of what is injected and for how long"))
    if not _text(s.blast_radius.get("scope")):
        problems.append(("error", "no blast radius: state which users, regions, or traffic share can be affected"))
    if not s.abort_criteria:
        problems.append(("error", "no abort criteria: say what observation stops the experiment, and who stops it"))
    for role in ROLES:
        if role in ("facilitator", "injector", "observer") and not s.roles.get(role):
            problems.append(("error", f"no {role} named"))
    raw_duration = s.raw.get("duration_min")
    if raw_duration is not None and _duration(raw_duration) is None:
        problems.append(("error", f"duration_min must be a whole number of minutes, not {_text(raw_duration)[:30]!r}"))
    elif s.duration_min <= 0:
        problems.append(("error", "duration_min must be greater than zero"))
    elif s.duration_min <= INJECT_MINUTE:
        problems.append(
            ("error", f"duration_min must be more than {INJECT_MINUTE}: the run sheet injects the fault at minute 2")
        )
    text_fields = [
        ("title", s.title),
        ("hypothesis", s.hypothesis),
        ("fault.kind", _text(s.fault.get("kind"))),
        ("fault.target", _text(s.fault.get("target"))),
        ("fault.description", _text(s.fault.get("description"))),
        ("blast_radius.scope", _text(s.blast_radius.get("scope"))),
    ]
    text_fields += [(f"abort_criteria[{i}]", c) for i, c in enumerate(s.abort_criteria, start=1)]
    for i, m in enumerate(s.steady_state, start=1):
        text_fields += [(f"steady_state[{i}].{k}", _text(m.get(k))) for k in ("metric", "expected", "source")]
    text_fields += [(f"roles.{k}", v) for k, v in s.roles.items()]
    for where, value in text_fields:
        if _PLACEHOLDER_RE.search(value):
            problems.append(("error", f"placeholder text in {where}: {value[:60]!r}"))
    return problems


def _table(headers: list[str], rows: list[list[str]]) -> list[str]:
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
    lines += ["| " + " | ".join(r) + " |" for r in rows]
    return lines


def run_sheet(s: Scenario) -> str:
    lines = [
        f"# Run sheet: {_md(s.title)}",
        "",
        "For the facilitator. Keep the abort criteria visible for the whole exercise.",
        "",
        f"**Hypothesis.** {_md(s.hypothesis)}",
        "",
        "## Roles",
        "",
    ]
    lines += [f"- **{role}**: {_md(s.roles.get(role)) or 'not assigned'}" for role in ROLES]
    lines += ["", "## Steady state (healthy before starting)", ""]
    lines += _table(
        ["Metric", "Expected", "Read from"],
        [
            [_cell(m.get("metric")), _cell(m.get("expected")), _cell(m.get("source")) or "not given"]
            for m in s.steady_state
        ],
    )
    lines += [
        "",
        "## Abort criteria (stop the experiment if any is true)",
        "",
    ]
    lines += [f"- {_md(c)}" for c in s.abort_criteria]
    max_customers = s.blast_radius.get("max_customers")
    lines += [
        "",
        "## Timeline",
        "",
        "| Minute | Action | Owner |",
        "| ---: | --- | --- |",
        "| 0 | Confirm steady state and blast radius with everyone | facilitator |",
        f"| {INJECT_MINUTE} | Inject: {_cell(s.fault.get('description'))} | injector |",
        f"| {s.duration_min} | Remove the fault and confirm recovery | injector |",
        f"| {s.duration_min + 5} | Hot wash: compare expected with observed | facilitator |",
        "",
        "## Blast radius",
        "",
        _md(s.blast_radius.get("scope")),
        "",
    ]
    if _text(max_customers):
        lines += [f"Maximum customers affected: {_md(max_customers)}.", ""]
    return "\n".join(lines)


def participant_brief(s: Scenario) -> str:
    lines = [
        f"# Game day: {_md(s.title)}",
        "",
        "We are running a planned experiment to test how the system behaves under a fault.",
        "",
        f"**What we expect.** {_md(s.hypothesis)}",
        "",
        "**What we will watch.**",
        "",
    ]
    lines += [f"- {_md(m.get('metric'))} (healthy: {_md(m.get('expected'))})" for m in s.steady_state]
    lines += [
        "",
        f"**Duration.** About {s.duration_min} minutes.",
        "",
        f"**Who can be affected.** {_md(s.blast_radius.get('scope'))}",
        "",
        "**How we stop.** The experiment stops immediately if any of these happens:",
        "",
    ]
    lines += [f"- {_md(c)}" for c in s.abort_criteria]
    lines += ["", "Anyone may call a stop. Report what you see in the observation log.", ""]
    return "\n".join(lines)


def observation_log(s: Scenario) -> str:
    headers = ["Time", "Metric", "Expected", "Observed", "Matches?", "Notes"]
    rows = [["", _cell(m.get("metric")), _cell(m.get("expected")), "", "", ""] for m in s.steady_state]
    rows += [["", "(anything unexpected)", "", "", "", ""]]
    lines = [f"# Observation log: {_md(s.title)}", "", "Fill in during the run. Use UTC times.", ""]
    lines += _table(headers, rows)
    lines.append("")
    return "\n".join(lines)
