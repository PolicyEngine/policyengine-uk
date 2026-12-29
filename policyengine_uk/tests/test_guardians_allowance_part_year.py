"""The annual model spreads a level award over 52 weeks (UC 83, HB 75F)."""

import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_guardians_allowance import CAP, capped_family


def reduction(scheme, weeks, year=2026, excess=5200, grace=0, disabled=False):
    situation = capped_family(year, scheme, 18000, weeks)
    # Undated region inputs start in the default year, leaving earlier
    # households in London. Enter the non-London region for this year.
    situation["households"]["home"]["region"] = {year: "SOUTH_EAST"}
    family = situation["benunits"]["family"]
    # Supply the counted total so that cash and other benefit rates don't
    # change the excess. The annual model keeps the old cap through 2016.
    limit = 26000 if year <= 2016 else 20000 if year < 2023 else 22020
    family["benefit_cap_welfare_benefits"] = {year: limit + excess}
    family["claims_universal_credit"] = {year: scheme == "universal_credit"}
    family["uc_benefit_cap_grace_period_months"] = {year: grace}
    family["housing_benefit_benefit_cap_grace_period_weeks"] = {year: grace}
    if disabled:
        situation["people"]["person1"]["pip_dl"] = {year: 3000}
    return Simulation(situation=situation).calculate("benefit_cap_reduction", year)[0]


@pytest.mark.parametrize("scheme", CAP)
@pytest.mark.parametrize("year", range(2015, 2031))
def test_start_of_exemption(scheme, year):
    # £100 per week for all 52 weeks before the change, then for 26.
    expected = 5200 if year <= 2016 else 2600
    assert reduction(scheme, 26, year) == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize("scheme", CAP)
@pytest.mark.parametrize("weeks", [0, 1, 4, 26, 51, 52, 104])
def test_weeks(scheme, weeks):
    expected = 100 * max(52 - weeks, 0)
    assert reduction(scheme, weeks) == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize("scheme", CAP)
@pytest.mark.parametrize("excess", [-1, 0, 1])
def test_limit(scheme, excess):
    assert reduction(scheme, 26, excess=excess) == pytest.approx(
        max(excess, 0) / 2, abs=0.01
    )


@pytest.mark.parametrize("scheme", CAP)
def test_another_exemption(scheme):
    assert reduction(scheme, 4, disabled=True) == pytest.approx(0, abs=0.01)


@pytest.mark.parametrize(
    "scheme,grace,expected",
    [
        ("universal_credit", 3, 2600),
        ("universal_credit", 9, 1300),
        ("housing_benefit", 13, 2600),
        ("housing_benefit", 39, 1300),
    ],
)
def test_overlapping_exemptions(scheme, grace, expected):
    # Without dates assume the shorter exemption falls inside the longer.
    assert reduction(scheme, 26, grace=grace) == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize(
    "country, expected", [("NORTHERN_IRELAND", 1980), ("WALES", 0)]
)
def test_entered_uc_with_no_exempt_assessment_period(country, expected):
    # A week that ends before the assessment date can leave all twelve
    # reductions in the entered award. £24,000 - £22,020 = £1,980.
    situation = capped_family(2026, "universal_credit", 24000, 1)
    situation["households"]["home"].update(
        country={2026: country}, region={2026: country}
    )
    situation["benunits"]["family"].update(
        claims_universal_credit={2026: True},
        benefit_cap_welfare_benefits={2026: 24000},
        uc_deductions={2026: 0},
        universal_credit={2026: 22020},
    )
    payment = Simulation(situation=situation).calculate(
        "northern_ireland_benefit_cap_payment", 2026
    )
    assert payment[0] == pytest.approx(expected, abs=0.01)
