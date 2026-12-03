from pathlib import Path

import pytest

from game_day_scenario_kit.scenario import ScenarioError, load, observation_log, participant_brief, run_sheet, validate


def errors_of(path: Path):
    return [m for severity, m in validate(load(path)) if severity == "error"]


REALISTIC_EXAMPLES = [
    "dependency-timeout",
    "zone-loss",
    "cache-flush",
    "database-failover",
    "bad-deploy",
]


def test_real_examples_are_valid(examples):
    assert errors_of(examples / "scenarios" / "dependency-timeout.yaml") == []
    assert errors_of(examples / "scenarios" / "zone-loss.yaml") == []


@pytest.mark.parametrize("name", REALISTIC_EXAMPLES)
def test_all_five_example_scenarios_validate_cleanly_and_render(examples, name):
    scenario = load(examples / "scenarios" / f"{name}.yaml")
    assert validate(scenario) == []
    sheet = run_sheet(scenario)
    assert scenario.title in sheet
    assert scenario.title in participant_brief(scenario)


def test_missing_abort_criteria_is_an_error(examples):
    errors = errors_of(examples / "scenarios" / "no-abort-criteria.yaml")
    assert "no abort criteria: say what observation stops the experiment, and who stops it" in errors


def test_undefined_steady_state_and_missing_expectation(tmp_path):
    path = tmp_path / "s.yaml"
    path.write_text(
        "title: t\nhypothesis: h\nfault: {kind: k, target: x, description: d}\n"
        "blast_radius: {scope: s}\nduration_min: 5\nabort_criteria: [stop]\n"
        "roles: {facilitator: a, injector: b, observer: c}\n"
    )
    assert any("undefined steady state" in m for m in errors_of(path))
    path.write_text(path.read_text().replace("roles:", "steady_state:\n  - {metric: up}\nroles:"))
    assert any("has no expected value" in m for m in errors_of(path))


def test_missing_roles_blast_radius_and_duration(tmp_path):
    path = tmp_path / "s.yaml"
    path.write_text(
        "title: t\nhypothesis: h\nsteady_state: [{metric: m, expected: e, source: s}]\n"
        "fault: {kind: k, target: x, description: d}\nabort_criteria: [stop]\n"
    )
    errors = errors_of(path)
    assert "no blast radius: state which users, regions, or traffic share can be affected" in errors
    assert "no facilitator named" in errors and "duration_min must be greater than zero" in errors


def test_placeholders_are_reported_each_field(examples):
    errors = errors_of(examples / "scenarios" / "blank-template.yaml")
    assert len(errors) >= 10
    assert any("placeholder text in title" in m for m in errors)


def test_missing_source_is_only_a_warning(tmp_path, examples):
    path = tmp_path / "s.yaml"
    text = (examples / "scenarios" / "dependency-timeout.yaml").read_text()
    path.write_text(text.replace('source: "dashboard: Checkout / outbox"', ""))
    problems = validate(load(path))
    assert ("warning", "steady state 3 (orders awaiting confirmation) names no source to read it from") in problems


def test_renders_from_the_same_scenario(examples):
    s = load(examples / "scenarios" / "dependency-timeout.yaml")
    sheet = run_sheet(s)
    brief = participant_brief(s)
    assert "## Abort criteria" in sheet and "checkout success ratio drops below 0.95" in sheet
    # The brief leaves out the injected fault's description; the hypothesis still names what is expected.
    assert s.fault["description"] not in brief
    assert s.hypothesis in brief
    assert "| Minute | Action | Owner |" in sheet
    log = observation_log(s)
    assert log.count("| checkout success ratio |") == 1 and "(anything unexpected)" in log


def test_invalid_yaml_and_non_mapping(tmp_path):
    path = tmp_path / "s.yaml"
    path.write_text("title: [\n")
    with pytest.raises(ScenarioError, match="invalid YAML"):
        load(path)
    path.write_text("- a\n- b\n")
    with pytest.raises(ScenarioError, match="expected a mapping"):
        load(path)


def _variant(tmp_path, examples, old: str, new: str) -> Path:
    """The dependency timeout example with one line changed."""
    text = (examples / "scenarios" / "dependency-timeout.yaml").read_text()
    assert old in text
    path = tmp_path / "variant.yaml"
    path.write_text(text.replace(old, new))
    return path


@pytest.mark.parametrize("value", [".inf", "-.inf", ".nan", "true", "15.5", '"15 minutes"', "[15]"])
def test_duration_that_is_not_a_whole_number_is_an_error_not_a_crash(tmp_path, examples, value):
    path = _variant(tmp_path, examples, "duration_min: 15", f"duration_min: {value}")
    errors = errors_of(path)
    assert any(m.startswith("duration_min must be a whole number of minutes") for m in errors), errors


@pytest.mark.parametrize("value", ["1", "2"])
def test_duration_that_ends_before_injection_is_an_error(tmp_path, examples, value):
    path = _variant(tmp_path, examples, "duration_min: 15", f"duration_min: {value}")
    assert any("injects the fault at minute 2" in m for m in errors_of(path))


def test_whole_number_durations_written_as_float_or_text_are_accepted(tmp_path, examples):
    for value in ("15.0", '"15"'):
        path = _variant(tmp_path, examples, "duration_min: 15", f"duration_min: {value}")
        assert load(path).duration_min == 15 and errors_of(path) == []


def test_empty_role_is_not_named_none(tmp_path, examples):
    path = _variant(tmp_path, examples, "  injector: Ben", "  injector:")
    assert "no injector named" in errors_of(path)
    path = _variant(tmp_path, examples, "  communications: Dee", "  communications:")
    assert errors_of(path) == []
    assert "- **communications**: not assigned" in run_sheet(load(path))


def test_empty_abort_criterion_does_not_count(tmp_path, examples):
    text = (examples / "scenarios" / "no-abort-criteria.yaml").read_text() + "abort_criteria:\n  -\n  - ''\n"
    path = tmp_path / "s.yaml"
    path.write_text(text)
    assert load(path).abort_criteria == []
    assert any(m.startswith("no abort criteria") for m in errors_of(path))


def test_whitespace_only_fields_are_missing(tmp_path, examples):
    path = _variant(tmp_path, examples, "title: Checkout survives a slow fraud check", 'title: "   "')
    assert "no title" in errors_of(path)
    path = _variant(tmp_path, examples, "  observer: Chris", '  observer: "  "')
    assert "no observer named" in errors_of(path)
    path = _variant(tmp_path, examples, "  target: fraud-check", '  target: " "')
    assert "fault needs a `kind` and a `target`" in errors_of(path)


def test_zero_is_a_valid_expected_value(tmp_path, examples):
    path = _variant(tmp_path, examples, 'expected: "under 50"', "expected: 0")
    assert validate(load(path)) == []
    assert "| orders awaiting confirmation | 0 | dashboard: Checkout / outbox |" in run_sheet(load(path))


def test_null_source_renders_as_not_given(tmp_path, examples):
    path = _variant(tmp_path, examples, 'source: "dashboard: Checkout / outbox"', "source:")
    s = load(path)
    assert ("warning", "steady state 3 (orders awaiting confirmation) names no source to read it from") in validate(s)
    sheet = run_sheet(s)
    assert "| orders awaiting confirmation | under 50 | not given |" in sheet
    assert "None" not in sheet


def test_zero_max_customers_is_printed(examples, tmp_path):
    assert "Maximum customers affected: 0." in run_sheet(load(examples / "scenarios" / "dependency-timeout.yaml"))
    path = _variant(tmp_path, examples, "  max_customers: 0\n", "")
    assert "Maximum customers" not in run_sheet(load(path))


@pytest.mark.parametrize("title", ["Lorem ipsum", "todo name it", "Fixme later"])
def test_placeholders_match_in_any_case(tmp_path, examples, title):
    path = _variant(tmp_path, examples, "title: Checkout survives a slow fraud check", f"title: {title}")
    assert any(m.startswith("placeholder text in title") for m in errors_of(path))


def test_pipes_and_line_breaks_do_not_break_markdown(tmp_path, examples):
    path = _variant(tmp_path, examples, 'expected: "under 50"', 'expected: "under 50 | alert"')
    text = path.read_text().replace(
        "  - checkout success ratio drops below 0.95 for two minutes",
        '  - "checkout success ratio drops\\n\\nbelow 0.95"',
    )
    text = text.replace(
        "title: Checkout survives a slow fraud check", 'title: "Checkout survives\\na slow fraud check"'
    )
    path.write_text(text)
    s = load(path)
    assert validate(s) == []
    sheet = run_sheet(s)
    assert sheet.startswith("# Run sheet: Checkout survives a slow fraud check\n")
    assert "| orders awaiting confirmation | under 50 \\| alert | dashboard: Checkout / outbox |" in sheet
    assert "- checkout success ratio drops below 0.95\n" in sheet
    assert "- checkout success ratio drops below 0.95\n" in participant_brief(s)
    assert "|  | orders awaiting confirmation | under 50 \\| alert |  |  |  |" in observation_log(s)


def test_wrongly_shaped_sections_are_named(tmp_path):
    path = tmp_path / "s.yaml"
    path.write_text("title: t\nroles: [a]\nsteady_state: [x]\nfault: 3\nabort_criteria: stop now\n")
    errors = errors_of(path)
    assert "`roles` must be a mapping, not list" in errors
    assert "`fault` must be a mapping, not int" in errors
    assert "`abort_criteria` must be a list, not str" in errors
    assert "steady state entry 1 must be a mapping with metric, expected, source" in errors
