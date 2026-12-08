"""Render the CI reports as Markdown for $GITHUB_STEP_SUMMARY.

The workflow used to carry these as inline heredocs; keeping them here means
they can be read, tested and changed without editing YAML.

Usage, from the api directory:
    uv run python report.py coverage   # reads coverage.json
    uv run python report.py mutation   # reads mutants/mutmut-cicd-stats.json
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
        "Report only: a low score does not fail this job.",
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


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[1] not in {"coverage", "mutation"}:
        print("usage: report.py {coverage|mutation}", file=sys.stderr)
        return 2

    if argv[1] == "coverage":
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


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
