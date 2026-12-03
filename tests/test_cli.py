from pathlib import Path

import pytest

from game_day_scenario_kit.cli import main


@pytest.fixture
def in_project(examples, monkeypatch):
    monkeypatch.chdir(examples.parent)


def test_render_run_sheet_matches_expected(examples, in_project, capsys):
    assert main(["render", "examples/scenarios/dependency-timeout.yaml"]) == 0
    assert capsys.readouterr().out == (examples / "expected-report.md").read_text()


def test_render_refused_without_abort_criteria(in_project, capsys):
    assert main(["render", "examples/scenarios/no-abort-criteria.yaml"]) == 2
    assert "not ready" in capsys.readouterr().err


def test_validate_exit_codes(in_project, capsys):
    assert main(["validate", "examples/scenarios/dependency-timeout.yaml"]) == 0
    assert "No problems found." in capsys.readouterr().out
    assert main(["validate", "examples/scenarios/no-abort-criteria.yaml"]) == 1
    assert "no abort criteria" in capsys.readouterr().out
    assert main(["validate", "examples/scenarios/no-abort-criteria.yaml", "--fail-on", "never"]) == 0
    capsys.readouterr()


def test_participant_brief_and_log_to_files(in_project, tmp_path, capsys):
    assert (
        main(
            [
                "render",
                "examples/scenarios/zone-loss.yaml",
                "--audience",
                "participant",
                "--out",
                str(tmp_path / "brief.md"),
            ]
        )
        == 0
    )
    assert (tmp_path / "brief.md").read_text().startswith("# Game day: Staging survives")
    assert main(["observation-log", "examples/scenarios/zone-loss.yaml", "--out", str(tmp_path / "log.md")]) == 0
    assert "| API success ratio |" in (tmp_path / "log.md").read_text()
    capsys.readouterr()


def test_invalid_scenario_file(in_project, tmp_path, capsys):
    assert main(["validate", str(tmp_path / "none.yaml")]) == 2
    assert "cannot read scenario" in capsys.readouterr().err


def test_observation_log_refused_for_invalid_scenario(in_project, tmp_path, capsys):
    out = tmp_path / "log.md"
    assert main(["observation-log", "examples/scenarios/no-abort-criteria.yaml", "--out", str(out)]) == 2
    assert "not ready" in capsys.readouterr().err
    assert not out.exists()


def test_unwritable_out_exits_2_without_traceback(in_project, tmp_path, capsys):
    missing = tmp_path / "no-such-dir" / "sheet.md"
    assert main(["render", "examples/scenarios/dependency-timeout.yaml", "--out", str(missing)]) == 2
    assert "cannot write output" in capsys.readouterr().err
    assert main(["observation-log", "examples/scenarios/zone-loss.yaml", "--out", str(missing)]) == 2
    assert "cannot write output" in capsys.readouterr().err


def test_infinite_duration_is_reported_not_raised(in_project, tmp_path, capsys):
    path = tmp_path / "s.yaml"
    text = Path("examples/scenarios/dependency-timeout.yaml").read_text(encoding="utf-8")
    path.write_text(text.replace("duration_min: 15", "duration_min: .inf"))
    assert main(["validate", str(path)]) == 1
    assert "duration_min must be a whole number of minutes" in capsys.readouterr().out
    assert main(["render", str(path)]) == 2
    capsys.readouterr()
