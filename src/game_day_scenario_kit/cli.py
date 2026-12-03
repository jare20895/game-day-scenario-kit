"""Command-line entry point. Reads a local scenario file and writes documents; never injects faults or touches systems."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .scenario import ScenarioError, load, observation_log, participant_brief, run_sheet, validate
from .scenario import _md as one_line

EXIT_OK = 0
EXIT_FINDINGS = 1
EXIT_INVALID = 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="game-day-scenario-kit",
        description="Validate game day scenarios and render run sheets, participant briefs, and observation logs.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    val = sub.add_parser("validate", help="check a scenario for missing or placeholder parts")
    val.add_argument("scenario", type=Path)
    val.add_argument("--format", choices=("md", "json"), default="md")
    val.add_argument("--fail-on", choices=("error", "warning", "never"), default="error")

    render = sub.add_parser(
        "render", help="render a run sheet or participant brief (refused if the scenario has errors)"
    )
    render.add_argument("scenario", type=Path)
    render.add_argument("--audience", choices=("facilitator", "participant"), default="facilitator")
    render.add_argument("--out", type=Path)

    log = sub.add_parser(
        "observation-log",
        help="render a blank observation log for the scenario's steady state (refused if the scenario has errors)",
    )
    log.add_argument("scenario", type=Path)
    log.add_argument("--out", type=Path)
    return parser


def _emit(text: str, out: Path | None) -> int:
    if out:
        try:
            out.write_text(text, encoding="utf-8")
        except OSError as exc:
            print(f"game-day-scenario-kit: {out}: cannot write output ({exc})", file=sys.stderr)
            return EXIT_INVALID
    else:
        sys.stdout.write(text)
    return EXIT_OK


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        scenario = load(args.scenario)
    except ScenarioError as exc:
        print(f"game-day-scenario-kit: {exc}", file=sys.stderr)
        return EXIT_INVALID
    problems = validate(scenario)
    errors = [m for severity, m in problems if severity == "error"]

    if args.command == "validate":
        warnings = [m for severity, m in problems if severity == "warning"]
        if args.format == "json":
            payload = {
                "tool": "game-day-scenario-kit",
                "version": __version__,
                "title": scenario.title,
                "errors": errors,
                "warnings": warnings,
            }
            sys.stdout.write(json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n")
        else:
            lines = [
                f"# Scenario check: {one_line(scenario.title) or '(untitled)'}",
                "",
                f"- Errors: {len(errors)}",
                f"- Warnings: {len(warnings)}",
                "",
            ]
            lines += [f"- error: {m}" for m in errors] + [f"- warning: {m}" for m in warnings]
            if not problems:
                lines.append("No problems found.")
            sys.stdout.write("\n".join(lines) + "\n")
        bad = bool(errors) or (args.fail_on == "warning" and bool(warnings))
        if args.fail_on == "never":
            return EXIT_OK
        return EXIT_FINDINGS if bad else EXIT_OK

    if errors:
        print(
            f"game-day-scenario-kit: scenario is not ready ({len(errors)} error(s), first: {errors[0]}); "
            "run `validate` to see them all",
            file=sys.stderr,
        )
        return EXIT_INVALID
    if args.command == "render":
        text = run_sheet(scenario) if args.audience == "facilitator" else participant_brief(scenario)
    else:
        text = observation_log(scenario)
    return _emit(text, args.out)


if __name__ == "__main__":
    raise SystemExit(main())
