This project uses [uv](https://docs.astral.sh/uv/) to manage Python versions and package dependencies

To install dependencies
```
uv sync
```

To run the api for development
```
uvicorn main:app --reload --log-config logging.yaml
```
## Mutation testing

The test suite says whether the code works; mutation testing says whether the
tests would notice if it stopped working. `mutmut` changes the code in small
ways — flipping a comparison, replacing a return value — and checks that a test
fails. A change no test notices is a *survivor*, and a survivor in code that is
supposed to be tested is a gap in the suite, not in the code.

See [ADR-0027](../docs/decisions/0027-use-mutation-testing-for-the-api.md) for why
`mutmut` was chosen over `cosmic-ray`.

To run it locally:

```
uv run --with mutmut==3.10.0 mutmut run
uv run --with mutmut==3.10.0 mutmut results   # what survived, by function
```

`mutmut` is deliberately **not** a project dependency: the application's locked
environment stays exactly as it ships, and the tool is pulled in only for the run.

Configuration lives in `pyproject.toml` under `[tool.mutmut]`: it mutates `cma/`
and **skips `*_test.py`**, because a mutant inside a test can only be "killed"
by that same test failing on itself — it measures nothing and doubles the runtime.

**Reading the score.** On 2026-12-08 the baseline was 91 of 853 mutants killed
(10.7%). That number is not comparable with the app's Stryker score: `mutmut`
mutates whole function bodies, so it produces many mutants that are equivalent
and cannot be killed. The score is reported, never enforced — the CI job does not
fail on a low score. What the report is for is finding *where* the gaps are:
`auth.py`, `server/__init__.py` and `main.py` had no tests at all at that baseline.

CI runs it weekly and on pull requests that touch `api/`; the report is kept as a
workflow artifact.
