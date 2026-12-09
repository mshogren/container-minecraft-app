from report import mutation_score, render_coverage, render_mutation


class TestRenderCoverage:
    @staticmethod
    def test_includes_lines_and_branches():
        md = render_coverage(
            {
                "percent_covered": 87.5,
                "covered_lines": 35,
                "num_statements": 40,
                "num_branches": 8,
                "covered_branches": 6,
            }
        )

        assert "| Lines | 87.50% | 35/40 |" in md
        assert "| Branches | 75.00% | 6/8 |" in md

    @staticmethod
    def test_omits_branches_when_none_measured():
        md = render_coverage({"percent_covered": 100.0, "covered_lines": 4, "num_statements": 4})

        assert "Lines" in md
        assert "Branches" not in md


class TestRenderMutation:
    @staticmethod
    def test_score_counts_killed_and_timeouts():
        md = render_mutation({"total": 10, "killed": 3, "timeout": 1, "survived": 6})

        assert "| **Score** | **40.00%** (killed + timeout / tested) |" in md

    @staticmethod
    def test_skipped_mutants_are_not_counted_as_tested():
        md = render_mutation({"total": 10, "killed": 4, "skipped": 5, "survived": 1})

        assert "| Skipped | 5 |" in md
        assert "**80.00%**" in md


class TestMutationScore:
    @staticmethod
    def test_counts_killed_and_timeouts_over_tested():
        assert mutation_score({"total": 10, "killed": 3, "timeout": 1, "survived": 6}) == 40.0

    @staticmethod
    def test_skipped_mutants_are_excluded_from_the_denominator():
        assert mutation_score({"total": 10, "killed": 4, "skipped": 5, "survived": 1}) == 80.0

    @staticmethod
    def test_empty_run_scores_zero_rather_than_dividing_by_zero():
        assert mutation_score({}) == 0.0
