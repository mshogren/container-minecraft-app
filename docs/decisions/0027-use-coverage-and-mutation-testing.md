# Use coverage and mutation testing across both layers

* Status: accepted
* Date: 2026-12-08

## Context and Problem Statement

Both layers of this application have test suites that pass, and neither says
much about whether those tests would notice a change in behaviour. Coverage
says which lines ran; it does not say whether anything was asserted about them.
Mutation testing says whether a change to the code makes a test fail, which is
the closest automated proxy for "would we catch this regression".

Where should these measurements exist, which tools, and what should they be
allowed to do to a build?

## Decision Drivers

* The app and the api are separate stacks — TypeScript/React and Python — so no
  single tool covers both.
* A number nobody trusts is worse than no number: measurements must be
  reproducible and honestly explained.
* Adding a tool must not change what ships. Test tooling belongs in the
  development environment, not the runtime one.
* The first result will be a baseline, not a target. A threshold chosen before
  anyone understands the baseline will either be ignored or disabled.

## Considered Options

* **Coverage only** — cheap, well understood, but blind to assertion quality.
* **Mutation testing only** — the sharper signal, but slower and, on its own,
  says nothing about untested surface area.
* **Coverage and mutation testing together, for both layers** — the two answer
  different questions and are more useful read side by side.
* **No measurement** — rely on review.

For the api's mutation tool, two implementations were measured on identical code:

* **mutmut 3**
* **cosmic-ray 8**

## Decision Outcome

Chosen option: **coverage and mutation testing together, for both layers**.

* **App coverage:** `@vitest/coverage-v8`, chosen over `@vitest/coverage-istanbul`
  for speed on a Vite/React project. The include list is explicit, because the
  include list is the denominator: without it, files no test imports are absent
  rather than uncovered, and the percentage describes only what was already
  tested.
* **App mutation:** StrykerJS with its vitest runner.
* **API coverage:** `pytest-cov`, reported the same way — a table in the job
  summary, no threshold.
* **API mutation:** mutmut.

Both were **report-only at first**: they published a number and never failed a
build. Once the baselines were measured (2026-12-08), floors were added so the
numbers cannot erode — app coverage lines 91 / statements 90 / functions 85 /
branches 70, app mutation 56%, api coverage 68%, api mutation 20%. Each floor sits
just under its measured baseline and is chosen per layer, because the two measure
different code in different ways.

Test tooling is a development dependency in each layer's own manifest
(`app/package.json`, `api/pyproject.toml`), pinned in the lockfile, so the
runtime environment is untouched.

### The two measurements disagree, which is the point

The app's first coverage run and first mutation run, on the same commit:

| | app |
|---|---|
| lines | 91.09% |
| statements | 90.69% |
| functions | 85.88% |
| branches | 70.07% |
| **mutation score** | **57.28%** |

Coverage says the tests reach most of the code. Mutation says they would not
notice roughly two in five changes to it. Either number alone would mislead:
coverage alone reads as healthy, mutation alone reads as a weak suite when much
of the gap is simply code no test touches.

### mutmut or cosmic-ray for the api

| | mutmut | cosmic-ray |
|---|---|---|
| mutants | 853 | 389 |
| killed | 91 (10.70%) | 83 (21.34%) |
| survived | 735 | 306 |
| errored | 27 | — |
| mutation time | **28s** | 6m35s |
| granularity | function bodies | AST nodes |

mutmut was chosen because it is an order of magnitude faster — cheap enough to
run on every pull request rather than only on a schedule — and because its
configuration sits in `pyproject.toml` next to the other tooling.

**The percentages are not comparable between the tools, or between the layers.**
mutmut mutates whole function bodies and produces many mutants that no test could
kill; cosmic-ray and Stryker mutate syntax nodes. What the two api tools agree on
is the useful part: the same ~85–90 mutants are caught, and the same modules are
untested.

## Consequences

Good, because

* A weak area becomes a number rather than an impression, and the two layers can
  be compared over time even if not against each other.
* The app's mutation run is fast enough to sit on every pull request; the api's
  is fast enough to sit in the existing `test-api` job.
* Coverage and mutation together distinguish "no tests here" from "tests that
  assert nothing".

Bad, because

* Two tools, two configurations and two vocabularies for the same idea.
* Mutation scores are easy to quote misleadingly: the api's figure looks far
  worse than the app's because it measures something coarser, not because the
  api's tests are worse.
* The api's mutmut run currently reports 27 errored mutants, which is unexplained
  and lowers confidence in its headline figure.
* Report-only means nobody is held to the number yet.

## Links

* [ADR-0011](0011-use-pytest-as-python-test-framework.md) - Use pytest as Python test framework
* [ADR-0025](0025-use-cypress-for-end-to-end-tests.md) - Use cypress for end-to-end tests
