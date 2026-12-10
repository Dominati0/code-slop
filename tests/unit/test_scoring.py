from codeslop_engine.models import Dimension
from codeslop_engine.scoring import SEVERITY_POINTS, WEIGHTS, size_factor

from tests.conftest import run


def test_weights_sum_to_one_and_cover_seven_dimensions():
    assert len(WEIGHTS) == 7 and set(WEIGHTS) == set(Dimension)
    assert abs(sum(WEIGHTS.values()) - 1) < 1e-9


def test_clean_code_scores_100(fixture_source):
    from codeslop_engine import analyze

    report = analyze(fixture_source("clean.py"), filename="clean.py")
    assert report.findings == []
    assert report.score.overall == 100


def test_sloppy_code_scores_lower_and_every_deduction_is_explained(fixture_source):
    from codeslop_engine import analyze

    report = analyze(fixture_source("sloppy.py"), filename="sloppy.py")
    assert report.score.overall < 90
    for dim in report.score.dimensions:
        assert 0 <= dim.score <= 100
        assert abs(dim.score - max(0, 100 - sum(d.points for d in dim.deductions))) < 1e-9
        for d in dim.deductions:
            assert d.points > 0 and d.reason and d.source


def test_overall_is_weighted_sum():
    report = run("def f(a=[]):\n    x = 1\n    return a\n")
    expected = sum(d.score * d.weight for d in report.score.dimensions)
    assert abs(report.score.overall - expected) < 1e-9


def test_finding_deduction_formula():
    report = run("def f(a=[]):\n    return a\n")
    reliability = next(d for d in report.score.dimensions if d.dimension == Dimension.RELIABILITY)
    [deduction] = reliability.deductions
    finding = next(f for f in report.findings if f.rule_id == "CS014")
    assert deduction.points == SEVERITY_POINTS[finding.severity] * finding.confidence / 1.0
    assert deduction.source == "CS014"


def test_size_factor_dampens_large_files():
    assert size_factor(50) == 1
    assert size_factor(400) == 2


def test_score_is_deterministic(fixture_source):
    from codeslop_engine import analyze

    source = fixture_source("sloppy.py")
    assert analyze(source).to_dict() == analyze(source).to_dict()
