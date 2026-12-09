"""Render the CI reports as Markdown for $GITHUB_STEP_SUMMARY.

The workflow used to carry these as inline heredocs; keeping them here means
they can be read, tested and changed without editing YAML.

Usage, from the api directory:
    uv run python report.py coverage            # reads coverage.json
    uv run python report.py mutation            # reads mutants/mutmut-cicd-stats.json
    uv run python report.py check --floor 20    # fails if the score is below
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

COVERAGE_PATH = Path("coverage.json")
MUTATION_PATH = Path("mutants/mutmut-cicd-stats.json")


def render_coverage(totals: dict) -> str:
    """Markdown for a coverage.py JSON report's totals."""
    lines = ["## Coverage (api)", "", "Report only: no threshold fails this job.", ""]
    lines += ["| Metric | Percent | Covered |", "|---|---|---|"]
    covered = totals.get("covered_lines", 0)
    statements = totals.get("num_statements", 0)
    lines.append(
        f"| Lines | {totals.get('percent_covered', 0):.2f}% | {covered}/{statements} |"
    )
    branches = totals.get("num_branches") or 0
    if branches:
        lines.append(
            f"| Branches | {100 * totals.get('covered_branches', 0) / branches:.2f}% "
            f"| {totals.get('covered_branches', 0)}/{branches} |"
        )
    return "\n".join(lines)


def render_mutation(stats: dict) -> str:
    """Markdown for mutmut's CI/CD stats."""
    total = int(stats.get("total", 0))
    killed = int(stats.get("killed", 0))
    timed_out = int(stats.get("timeout", 0))
    skipped = int(stats.get("skipped", 0))
    survived = int(stats.get("survived", 0))
    tested = max(total - skipped, 1)
    score = 100 * (killed + timed_out) / tested
    lines = [
        "## Mutation testing (api)",
        "",
        "A separate step fails the build below the floor; this table is the detail.",
        "",
        "| | Mutants |",
        "|---|---|",
        f"| Total | {total} |",
        f"| Killed | {killed} |",
        f"| Survived | {survived} |",
        f"| Timeout | {timed_out} |",
        f"| Skipped | {skipped} |",
        f"| **Score** | **{score:.2f}%** (killed + timeout / tested) |",
    ]
    return "\n".join(lines)


def mutation_score(stats: dict) -> float:
    """Percentage of tested mutants that were detected."""
    total = int(stats.get("total", 0))
    killed = int(stats.get("killed", 0))
    timed_out = int(stats.get("timeout", 0))
    skipped = int(stats.get("skipped", 0))
    return 100 * (killed + timed_out) / max(total - skipped, 1)


def check_floor(argv: list[str]) -> int:
    """Exit 1 when the mutation score is below the floor given after --floor."""
    floor = float(argv[argv.index("--floor") + 1]) if "--floor" in argv else 0.0
    if not MUTATION_PATH.exists():
        print("no mutation stats found; cannot check the floor", file=sys.stderr)
        return 1
    score = mutation_score(json.loads(MUTATION_PATH.read_text(encoding="utf-8")))
    print(f"mutation score {score:.2f}%, floor {floor:.2f}%")
    if score < floor:
        print("below the floor", file=sys.stderr)
        return 1
    return 0


def report(kind: str) -> int:
    """Print the Markdown for one report; missing input is a note, not an error."""
    if kind == "coverage":
        if not COVERAGE_PATH.exists():
            print("## Coverage (api)\n\nNo coverage report was produced.")
            return 0
        totals = json.loads(COVERAGE_PATH.read_text(encoding="utf-8"))["totals"]
        print(render_coverage(totals))
        return 0
    if not MUTATION_PATH.exists():
        print("## Mutation testing (api)\n\nNo mutation stats were produced.")
        return 0
    print(render_mutation(json.loads(MUTATION_PATH.read_text(encoding="utf-8"))))
    return 0


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[1] not in {"coverage", "mutation", "check"}:
        print("usage: report.py {coverage|mutation|check --floor N}", file=sys.stderr)
        return 2
    if argv[1] == "check":
        return check_floor(argv)
    return report(argv[1])


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
