# Use mutation testing for the API

* Status: accepted
* Date: 2026-12-08

## Context and Problem Statement

The API's test suite passes, but a passing suite does not say whether the tests
would notice a change in behaviour. Coverage does not answer that either: a line
can be executed by a test that asserts nothing about it.

Which tool should measure that for the API, and how should its result be used?

## Decision Drivers

* The answer has to be comparable with the app, which uses StrykerJS.
* The API imports itself as `cma.<module>`, so the tool must tolerate an
  arbitrary package name.
* It must run unattended in CI, within a reasonable time, and fit the existing
  `test-api` job rather than adding a workflow that duplicates its setup.
* It must not turn red builds into a second, unexplained source of failures
  while the baseline is still being understood.

## Considered Options

* **mutmut 3**
* **cosmic-ray 8**
* No mutation testing: rely on coverage

## Decision Outcome

Chosen option: "mutmut 3", because it is the fastest of the two by an order of
magnitude (28 seconds against 6 minutes 35 seconds for the same code), which
makes it affordable on every pull request rather than only weekly, and because
its configuration lives in `pyproject.toml` next to the other tooling
configuration.

`mutmut` is a **development dependency** in `api/pyproject.toml`, so it is part of
the locked environment the tests already use, and it runs as a step inside the
existing `test-api` job — no second workflow, no second `uv sync`.

The score is **reported, never enforced**: `mutmut` exits successfully whatever
the score, so a weak area shows up as information rather than a failed build.
A threshold can be added once the baseline is understood and agreed.

### Measured comparison (same commit, after the `src` → `cma` rename)

| | mutmut | cosmic-ray |
|---|---|---|
| mutants | 853 | 389 |
| killed | 91 (10.70%) | 83 (21.34%) |
| survived | 735 | 306 |
| errored | 27 | — |
| mutation time | **28s** | 6m35s |
| granularity | function bodies | AST nodes |

**The percentages are not comparable.** mutmut mutates whole function bodies,
producing roughly twice as many mutants, many of which are equivalent and could
not be killed by any test. cosmic-ray mutates AST nodes, the same granularity as
Stryker, so its percentage can be read beside the app's.

Both tools agree on the part that matters: the same ~85–90 mutants are caught,
and the same modules are untested — `auth.py`, `server/__init__.py`, `main.py`.

## Consequences

Good, because

* A weak area is now visible as a number instead of an impression.
* The run is cheap enough to sit on every pull request.
* The configuration is three lines in `pyproject.toml`.

Bad, because

* mutmut's score reads low compared with the app's Stryker score, and the two
  measure different things; the number needs its caveat wherever it is quoted.
* 27 mutants error rather than score, which is unexplained and lowers trust in
  the headline figure.
* Mutation testing is only as useful as the tests are fast; a slow suite makes
  the run slow in proportion.

## Links

* [ADR-0011](0011-use-pytest-as-python-test-framework.md) - Use pytest as Python test framework
* [ADR-0027 comparison PR](https://github.com/mshogren/container-minecraft-app/pull/3285) - the cosmic-ray harness the numbers above came from
