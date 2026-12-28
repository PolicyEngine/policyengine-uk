import pytest

from policyengine_uk import Simulation


def cash(year, weeks, entitled=True):
    s = Simulation(situation={"people": {"a": {"age": {year: 40}, "is_entitled_to_guardians_allowance": {year: entitled}, "guardians_allowance_full_rate_child_weeks": {year: weeks}}}})
    return float(s.calculate("guardians_allowance", year)[0])


def test_before_2024():
    for year in (2015, 2019, 2023):
        assert cash(year, 0) == cash(year, -5) == cash(year, 52, False) == 0
        with pytest.raises(ValueError, match="direct cash"):
            cash(year, 1)
    assert cash(2024, 1) == pytest.approx(21.75)
