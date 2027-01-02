"""Pension-age HB, SI 2006/214 reg 33(12) and SR 2006/406 reg 31(11)."""

import pytest
from policyengine_core.periods import period

from policyengine_uk import Simulation
from policyengine_uk.tests.test_part_2_capital_income_properties import (
    LOCATIONS,
    NI_LOCATION,
    situation,
)
from policyengine_uk.utils.part_2_tax import calculated_tax

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
EDINBURGH = ("SCOTLAND", "CITY_OF_EDINBURGH")


def worker(pension, pay, tax, share=0, **extra):
    facts = dict(
        age=72,
        private_pension_income=pension,
        employment_income=pay,
        employment_income_tax_paid=tax,
        part_2_capital_income=share,
        part_2_capital_income_in_private_pension=share,
        part_2_capital_value=10_000 if share else 0,
    )
    return facts | extra


def awards(location, rent, earner, pension=12_570, *, carer=False, claim=False):
    partner = dict(age=72, private_pension_income=pension)
    if carer:
        partner["care_hours"] = 35
    if claim:
        earner.update(age=92, is_male=True)
        partner.update(age=85, is_male=False)
    cases = [
        (location, pair, 0, False) for pair in ((earner, partner), (partner, earner))
    ]
    facts = situation(2026, cases, rent=rent)
    if claim:
        for unit in facts["benunits"].values():
            unit["claims_married_couples_allowance"] = {2026: True}
            unit["married_couples_allowance_goes_to_husband"] = {2026: False}
    return Simulation(situation=facts).calculate("housing_benefit", 2026)


def test_allowance_recovers_without_pay():
    # ITA s 35. Tax £34,782.05 less £5,551.07 on the pension alone
    # exceeds PAYE. £106,100 + £4,495.40 - £34,782.05 - £1,040.
    # Rent less 65% above 52 x (£383.35 + £48.15).
    pay = worker(40_000, 66_000, 29_000, self_employment_income=100)
    assert awards(EDINBURGH, 38_000, pay, 0, carer=True) == pytest.approx(
        [3_982.0225] * 2, abs=0.001
    )


def test_interest_covered_without_pay():
    # £10,000 fits under £12,570 without earnings. No savings tax to
    # exclude. £125,000 + £4,495.40 - £49,881.55 - £1,040 = £78,573.85.
    pay = worker(
        5_000,
        80_000,
        25_000,
        self_employment_income=40_000,
        savings_interest_income=5_000,
    )
    monthly = awards(EDINBURGH, 60_000, pay, 0, carer=True) / 12
    assert monthly == pytest.approx([23_511.6975 / 12] * 2, abs=0.001)


def test_gift_covered_by_actual_tax():
    # ITA ss 423-425. £786 covers £250. £400 net fits under £520.
    # Rent less 65% of (£10,000 + £12,570 - £19,934.20).
    pay = worker(16_000, 500, 100, 6_000, gift_aid=1_000)
    assert awards(NI_LOCATION, 13_000, pay) == pytest.approx(
        [11_286.7300] * 2, abs=0.001
    )


@pytest.mark.parametrize(
    "pay,pension,rent,expected",
    [
        # ITA s 46. £1,170 covers £686 for the higher earner alone.
        # £15,500 + £16,000 - £686 = £30,814.
        (worker(21_500, 500, 0, 6_000), 16_000, 15_000, 7_928.1300),
        # ITA s 45. (£11,700 - £5,800 / 2) x 10% = £880.
        # £34,500 - £4,386 + £880 + £12,570 = £43,564.
        (worker(44_500, 500, 100, 10_000), 12_570, 25_000, 9_640.6300),
    ],
)
def test_married_couples_allowance(pay, pension, rent, expected):
    assert awards(NI_LOCATION, rent, pay, pension, claim=True) == pytest.approx(
        [expected] * 2, abs=0.001
    )


def test_counted_interest():
    # ITA s 12B. £50,275 gives £500 PSA. On the counted base £500
    # bears 20%. £48,765 + £1,000 + £12,570 - £7,239 - £100.
    pay = worker(
        48_765,
        500,
        100,
        benefits_in_kind=10,
        savings_interest_income=1_000,
        part_2_capital_income=1_000,
        part_2_capital_value=11_000,
    )
    assert awards(NI_LOCATION, 25_000, pay) == pytest.approx(
        [2_209.8300] * 2, abs=0.001
    )


def test_contributions_supported_by_car():
    # FA 2004 ss 188-190. £8,000 relieved. Half absorbs the pay.
    # £22,000 + £12,570 - 20% x (£26,000 - £20,570) = £33,484.
    pay = worker(
        22_000, 4_000, 800, benefits_in_kind=4_000, personal_pension_contributions=8_000
    )
    assert awards(NI_LOCATION, 13_000, pay) == pytest.approx(
        [4_192.6300] * 2, abs=0.001
    )


def test_loss_is_not_positive_self_employment_income():
    # NI excludes £800 car tax. GB remains on the ordinary payroll route.
    # £15,570 - £200 + £13,000 - £86 + £3,000 - £600 - £520 = £30,164.
    pay = worker(15_570, 3_000, 600, trading_loss=2_000, benefits_in_kind=4_000)
    for location, expected in ((NI_LOCATION, 8_350.6300), (LOCATIONS[0], 8_870.6300)):
        assert awards(location, 15_000, pay, 13_000) == pytest.approx(
            [expected] * 2, abs=0.001
        )


def test_gift_shortfall_with_car():
    # £250 less £30 actual tax restricts the allowance by £1,100.
    # £9,750 - £9,500 bears £50, covered by the £120 PAYE.
    # £9,250 + £400 + £100 - £120 - £260 = £9,370.
    # £13,000 - 65% x (£9,370 - 52 x £166.05).
    pay = worker(
        9_250,
        400,
        120,
        self_employment_income=100,
        benefits_in_kind=1_000,
        gift_aid=1_000,
    )
    facts = situation(2015, [(EDINBURGH, [pay], 0, False)], rent=13_000)
    assert Simulation(situation=facts).calculate("housing_benefit", 2015)[
        0
    ] == pytest.approx(12_521.9900, abs=0.001)


def test_car_crosses_relief_limits():
    # Counted income £1 below each limit, actual income £1 above.
    # ITA s 35 rounds the remaining allowance up to whole pounds.
    # At £50,271 the PSA halves. At £125,141 it disappears.
    # At £39,201 the married couple's allowance falls by 50p.
    cases = []
    for limit in (100_000, 125_140, 50_270, 39_200):
        earner = worker(limit - 501, 500, 100, benefits_in_kind=2, age=92)
        cases.append((NI_LOCATION, [earner, dict(age=85)], 0, False))
    facts = situation(2026, cases)
    for unit in facts["benunits"].values():
        unit["claims_married_couples_allowance"] = {2026: True}
        unit["married_couples_allowance_goes_to_husband"] = {2026: False}
    sim = Simulation(situation=facts)

    def limits(person, year):
        return [
            person("personal_allowance", year)[0],
            person("personal_allowance", year)[2],
            person("savings_allowance", year)[2],
            person("savings_allowance", year)[4],
            person("married_couples_allowance_from_claim", year)[6],
        ]

    people = sim.populations["person"]
    result = calculated_tax(
        people,
        period(2026),
        {"benefits_in_kind": people.empty_array()},
        limits,
        keep_reliefs=True,
        payroll_parameters=sim.tax_benefit_system.parameters,
    )
    assert result == pytest.approx(
        [12_570.0000, 0.0000, 0.0000, 500.0000, 11_699.5000], abs=0.001
    )


def test_entered_allowance_stays_without_pay():
    # With £9,570 explicitly entered, the £40,000 pension bears
    # £5,551.07 + 21% x £3,000. PAYE exceeds the increment by £399.02.
    # £3,982.0225 + 65% x £399.02.
    pay = worker(
        40_000, 66_000, 29_000, self_employment_income=100, personal_allowance=9_570
    )
    partner = dict(age=72, care_hours=35, personal_allowance=12_570)
    cases = [(EDINBURGH, pair, 0, False) for pair in ((pay, partner), (partner, pay))]
    facts = situation(2026, cases, rent=38_000)
    assert Simulation(situation=facts).calculate(
        "housing_benefit", 2026
    ) == pytest.approx([4_241.3855] * 2, abs=0.001)


def test_gift_covered_beside_profit():
    # As in Belfast, the £250 gift tax is covered and the £10 profit
    # leaves £410 net within the £520 disregard.
    pay = worker(16_000, 500, 100, 6_000, gift_aid=1_000, self_employment_income=10)
    assert awards(LOCATIONS[0], 13_000, pay) == pytest.approx(
        [11_286.7300] * 2, abs=0.001
    )
