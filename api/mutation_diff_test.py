import pytest

from mutation_diff import (KILLED, changed_modules, main, mutant_module,
                           render)


class TestMutantModule:
    @staticmethod
    @pytest.mark.parametrize("name, expected", [
        ("cma.server.port.x_parse__mutmut_1", "cma.server.port"),
        ("cma.auth.xǁAuthErrorǁ__init____mutmut_2", "cma.auth"),
        ("cma.settings.x_Settings__mutmut_10", "cma.settings"),
    ])
    def test_strips_the_mutant_and_the_function(name, expected):
        assert mutant_module(name) == expected

    @staticmethod
    def test_a_name_without_a_mutant_marker_still_maps_to_its_module():
        # mutmut always writes the marker; this keeps the helper total rather than
        # dropping a name it does not recognise.
        assert mutant_module("cma.server.port.x_parse") == "cma.server.port"


class TestRender:
    @staticmethod
    def test_scores_killed_and_timeout_over_the_mutants_that_ran():
        rows = [
            ("cma.server.port.x_a__mutmut_1", "killed"),
            ("cma.server.port.x_a__mutmut_2", "timeout"),
            ("cma.server.port.x_b__mutmut_1", "survived"),
            ("cma.server.port.x_b__mutmut_2", "no tests"),
        ]

        body, score = render({"cma.server.port"}, rows)

        assert score == pytest.approx(100 * 2 / 3)
        assert "| In scope | 4 |" in body
        assert "| no tests | 1 |" in body

    @staticmethod
    def test_ignores_modules_outside_the_change():
        rows = [
            ("cma.server.port.x_a__mutmut_1", "killed"),
            ("cma.auth.x_get_token__mutmut_1", "survived"),
        ]

        body, score = render({"cma.server.port"}, rows)

        assert score == 100
        assert "| In scope | 1 |" in body

    @staticmethod
    def test_a_module_no_test_reaches_has_no_score():
        rows = [("cma.server.port.x_a__mutmut_1", "no tests")]

        body, score = render({"cma.server.port"}, rows)

        assert score is None
        assert "no mutant in the changed modules is reached by a test" in body

    @staticmethod
    def test_the_killed_set_matches_what_counts_as_detected():
        assert KILLED == {"killed", "timeout"}


# pylint: disable=too-few-public-methods
class TestChangedModules:
    @staticmethod
    def test_only_cma_sources_are_scope():
        # mutmut's source_paths is ["cma"], so a change to api/main.py, report.py or
        # a script must not open the gate.
        modules = changed_modules("origin/main")
        assert all(module.startswith("cma.") for module in modules if module != "mutation_diff")


class TestMain:
    @staticmethod
    def _runner(diff: str, results_text: str = ""):
        def run(*args):
            if args[1] == "merge-base":
                return "base-sha"
            if args[1] == "diff":
                return diff
            return results_text
        return run

    @staticmethod
    def test_missing_results_fail_with_a_note(tmp_path):
        code = main(environ={}, run=TestMain._runner(""), results_dir=tmp_path / "absent")

        assert code == 1

    @staticmethod
    def test_no_changed_modules_pass(tmp_path):
        results_dir = tmp_path / "mutants"
        results_dir.mkdir()

        code = main(environ={}, run=TestMain._runner(""), results_dir=results_dir)

        assert code == 0

    @staticmethod
    def test_more_modules_than_the_cap_pass(tmp_path):
        results_dir = tmp_path / "mutants"
        results_dir.mkdir()
        diff = "\n".join(f"api/cma/mod{i}.py" for i in range(30))

        code = main(environ={}, run=TestMain._runner(diff), results_dir=results_dir)

        assert code == 0

    @staticmethod
    def test_a_score_below_the_threshold_fails(tmp_path):
        results_dir = tmp_path / "mutants"
        results_dir.mkdir()
        rows = "\n".join(f"cma.port.x_a__mutmut_{i}: survived" for i in range(3))

        code = main(
            environ={"MUTATION_BREAK": "90"},
            run=TestMain._runner("api/cma/port.py", rows),
            results_dir=results_dir,
        )

        assert code == 1

    @staticmethod
    def test_report_only_passes_even_below_the_threshold(tmp_path):
        results_dir = tmp_path / "mutants"
        results_dir.mkdir()
        rows = "cma.port.x_a__mutmut_1: survived"

        code = main(
            environ={"MUTATION_BREAK": "90", "MUTATION_REPORT_ONLY": "1"},
            run=TestMain._runner("api/cma/port.py", rows),
            results_dir=results_dir,
        )

        assert code == 0

    @staticmethod
    def test_a_perfect_score_passes(tmp_path):
        results_dir = tmp_path / "mutants"
        results_dir.mkdir()
        rows = "cma.port.x_a__mutmut_1: killed"

        code = main(
            environ={"MUTATION_BREAK": "90"},
            run=TestMain._runner("api/cma/port.py", rows),
            results_dir=results_dir,
        )

        assert code == 0
