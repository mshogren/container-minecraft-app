"""Score mutation testing on the modules a pull request changes.

Usage, from the api directory, after `mutmut run`:

    BASE_REF=origin/main MUTATION_BREAK=60 uv run python mutation_diff.py

Why the score is scoped rather than compared with the base commit: mutmut builds
its mutants from the code, so the population changes whenever the code does. A
new function adds mutants and the overall score falls with no test getting worse.
Restricting the score to changed modules removes the comparison — those mutants
did not exist before the change.

Environment:
    BASE_REF            ref to compare against (default origin/main)
    MUTATION_BREAK      minimum score in percent (default 60)
    MUTATION_REPORT_ONLY  any value: report, never fail
    MUTATION_MAX_FILES  cap on changed modules (default 25)

Denominator: mutants that ran. "No tests" is excluded and reported separately —
whether a line is reached at all is coverage's question, not mutation's.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Mapping
import subprocess
import sys
from pathlib import Path

RESULTS = Path("mutants")
CHANGED = ("cma/**/*.py",)
EXCLUDED = ("*_test.py",)

KILLED = {"killed", "timeout"}


def shell(*args: str) -> str:
    return subprocess.run(args, capture_output=True, text=True, check=True).stdout


# A command runner, narrowed to what this script needs: same shape as shell(), so a
# test can hand over a stand-in instead of running git and mutmut.
Runner = Callable[..., str]


def changed_modules(base_ref: str, run: Runner = shell) -> set[str]:
    base = run("git", "merge-base", "HEAD", base_ref).strip()
    files = run("git", "diff", "--name-only", "--diff-filter=ACMR", base, "HEAD").splitlines()
    modules = set()
    for name in (line.strip() for line in files):
        # Only what mutmut mutates: [tool.mutmut] source_paths = ["cma"]. CI scripts and
        # the generated api/mutants/ copy are not mutated, so they are not in scope.
        if not name.startswith("api/cma/") or not name.endswith(".py"):
            continue
        if name.endswith("_test.py"):
            continue
        relative = name[len("api/"):]
        modules.add(relative[:-3].replace("/", "."))
    return modules


def mutant_module(name: str) -> str:
    """`cma.server.port.x_parse__mutmut_1` -> `cma.server.port`."""
    head = name.split("__mutmut_")[0]
    return head.rsplit(".", 1)[0]


def results(run: Runner = shell) -> list[tuple[str, str]]:
    out = run("uv", "run", "mutmut", "results", "--all", "true")
    rows = []
    for line in out.splitlines():
        line = line.strip()
        if not line or ":" not in line:
            continue
        name, status = line.rsplit(":", 1)
        rows.append((name.strip(), status.strip()))
    return rows


def render(modules: set[str], rows: list[tuple[str, str]]) -> tuple[str, int | None]:
    scoped = [(n, s) for n, s in rows if mutant_module(n) in modules]
    counts: dict[str, int] = {}
    for _, status in scoped:
        counts[status] = counts.get(status, 0) + 1
    ran = len(scoped) - counts.get("no tests", 0) - counts.get("skipped", 0)
    killed = sum(counts.get(s, 0) for s in KILLED)
    score = (100 * killed / ran) if ran else None

    lines = [
        "## Mutation testing (changed modules, api)",
        "",
        f"Scope: {', '.join(f'`{m}`' for m in sorted(modules))}",
        "",
        "| | Mutants |",
        "|---|---|",
        f"| In scope | {len(scoped)} |",
    ]
    for status in ("killed", "survived", "timeout", "no tests", "skipped", "suspicious"):
        if counts.get(status):
            lines.append(f"| {status} | {counts[status]} |")
    if score is None:
        lines.append("| **Score** | no mutant in the changed modules is reached by a test |")
    else:
        lines.append(f"| **Score** | **{score:.2f}%** (killed + timeout of {ran} that ran) |")
    return "\n".join(lines), score


def main(
    environ: Mapping[str, str] | None = None,
    run: Runner = shell,
    results_dir: Path = RESULTS,
) -> int:
    """The whole run. Its inputs are arguments so the decisions can be tested."""
    environ = os.environ if environ is None else environ
    base_ref = environ.get("BASE_REF", "origin/main")
    threshold = float(environ.get("MUTATION_BREAK", "60"))
    report_only = bool(environ.get("MUTATION_REPORT_ONLY"))
    max_files = int(environ.get("MUTATION_MAX_FILES", "25"))

    if not results_dir.exists():
        print("## Mutation testing (changed modules, api)")
        print()
        print("No mutmut results; did `mutmut run` succeed?")
        return 1

    modules = changed_modules(base_ref, run)
    if not modules:
        print("## Mutation testing (changed modules, api)")
        print()
        print("No mutable api files changed.")
        return 0
    if len(modules) > max_files:
        print("## Mutation testing (changed modules, api)")
        print()
        print(f"{len(modules)} modules changed, more than the cap of {max_files}.")
        print("Raise MUTATION_MAX_FILES if this is expected; a change this wide")
        print("is better reviewed than gated.")
        return 0

    body, score = render(modules, results(run))
    print(body)
    if score is None or report_only:
        return 0
    return 0 if score >= threshold else 1


if __name__ == "__main__":
    sys.exit(main())
