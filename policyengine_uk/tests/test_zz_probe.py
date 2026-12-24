import numpy as np, pytest
import test_payroll_report_with_other_income as t

@pytest.mark.parametrize("pension_age", [False, True])
@pytest.mark.parametrize("year", range(2015, 2027))
def test_wide(year, pension_age, monkeypatch):
    h, o = t.check_against_separate_runs(year, 240, pension_age, monkeypatch)
    print(year, pension_age, (o > h + 1).sum())
