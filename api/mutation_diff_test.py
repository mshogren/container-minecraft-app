import pytest

from mutation_diff import KILLED, changed_modules, mutant_module, render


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
