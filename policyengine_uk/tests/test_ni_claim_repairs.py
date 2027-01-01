"""Working-age claims before UC opened in Northern Ireland."""

import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_universal_credit_northern_ireland_start_properties import (
    situation,
)

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

STUDENT = dict(is_in_full_time_education=True, in_HE=True)
SUPPORT = dict(uc_limited_capability_for_work=True, uc_limited_capability_for_WRA=True)


def examples(year):
    cases = []

    def add(ages, children=(), rent=0, pay=0, hours=None, protected=False, **facts):
        cases.append((ages, children, rent, pay, hours, protected, facts))

    for pay in (0, 5000):
        add([20], rent=4000, pay=pay, **STUDENT)
    add([30], [3], 4000, **STUDENT)
    for status in ("RETIRED", "OTHER_INACTIVE"):
        add([35], employment_status=status)
    if year == 2016:
        add([30], [3], iidb_reported=1747.20)
        add([40], iidb_reported=1747.20)
        add([30, 29], [0], maternity_allowance_reported=5443.62)
        add([35], [2, 7], 10400, 12000, 30, True)
        add([35], [2], 3900, 6240, 15.99, True)
        add([35, 36], [2, 7], 7000, 15000, 35, True)
        add([38, 39], [2, 8], 4160, esa_income_reported=7482.80)
        add([35], rent=4000, esa_income_reported=5311.80)
        for hours in (None, 30):
            add([30], [], 4000, 11500, hours)
    if year == 2017:
        add([35], [2], 3900, 6240, 16.01)
        for hours in (None, 30):
            add([35], [2], 7000, 9000, hours)
        reports = dict(child_tax_credit_reported=1, housing_benefit_reported=1)
        add([38, 39], [2, 8], 4160, **reports)
        add([35], [3, 4], 0, 12000, 30, working_tax_credit_reported=1)
        add([35], rent=3900, housing_benefit_reported=1)
        for children in ([2, 8], [3, 4]):
            add([35], children, 4160, **reports)
        add([30], **SUPPORT)
    homes = situation(
        year,
        [
            dict(
                adults=ages,
                children=children,
                earnings=pay,
                would_claim_uc=i not in (3, 4),
                tenure="RENT_FROM_COUNCIL" if rent else "OWNED_OUTRIGHT",
            )
            for i, (ages, children, rent, pay, *_) in enumerate(cases)
        ],
    )
    for i, (_, _, rent, _, hours, protected, facts) in enumerate(cases):
        adult = homes["people"][f"a{i}_0"]
        del adult["weekly_hours"]
        if hours is not None:
            adult["weekly_hours"] = {year: hours}
        adult.update({name: {year: value} for name, value in facts.items()})
        homes["households"][f"h{i}"]["rent"] = {year: rent}
        if protected:
            homes["benunits"][f"b{i}"]["housing_benefit_family_premium_category"] = {
                year: "ORDINARY_PROTECTED"
            }
    if year == 2016:
        # £13,367.20 net pay assumes no £220 marriage tax reduction.
        homes["benunits"]["b10"]["is_married"] = {year: False}
    return homes


@pytest.mark.parametrize("year", [2015, 2016, 2017])
def test_new_claims(year):
    sim = Simulation(situation=examples(year))

    def check(name, index, amount):
        assert sim.calculate(name, year)[index] == pytest.approx(amount, abs=0.001)

    # SR 2006/405 reg 53 exempts the student lone parent.
    for i, amount in enumerate((0, 0, 4000.0000)):
        check("housing_benefit", i, amount)
    for i in (3, 4):
        check("jsa_income", i, 0)


def test_income_and_weeks():
    sim = Simulation(situation=examples(2016))
    # £73.10 x 52 less IIDB. MA exceeds £114.85 for 39 weeks.
    assert sim.calculate("income_support", 2016)[5] == pytest.approx(
        2054.0000, abs=0.001
    )
    assert sim.calculate("jsa_income", 2016)[6:8] == pytest.approx(
        [2054.0000, 1493.0500], abs=0.001
    )


def test_rent_and_hours():
    sim = Simulation(situation=examples(2016))
    # Sch 4 adds £66.90 per child and protected £17.45 per family.
    # Rent less 65% of excess income (£6,075.60, £81.40, £5,494.60).
    assert sim.calculate("housing_benefit", 2016)[8:13] == pytest.approx(
        [6450.8600, 3847.0900, 3428.5100, 4160.0000, 4000.0000], abs=0.001
    )
    assert sim.calculate("child_tax_credit", 2016)[11] == pytest.approx(
        6110.1000, abs=0.001
    )
    # £2,770.35 less 41% of £5,080 only with 30 hours entered.
    assert sim.calculate("working_tax_credit", 2016)[13:] == pytest.approx(
        [0, 687.5500], abs=0.001
    )


def test_reports_and_support():
    sim = Simulation(situation=examples(2017))
    # £3,900 less 65% of £4,070.80. At £9,000, net pay £8,899.68,
    # CTC £3,328.80 and £1,300 disregard against £7,280. At 30 hours
    # add £3,723.70 WTC and another £889.20 disregard.
    assert sim.calculate("housing_benefit", 2017)[5:9] == pytest.approx(
        [1253.9800, 4628.4880, 2786.0630, 4160.0000], abs=0.001
    )
    assert sim.calculate("child_tax_credit", 2017)[9] == pytest.approx(
        6110.1000, abs=0.001
    )
    assert sim.calculate("jsa_income", 2017)[[8, 10]] == pytest.approx(
        [5972.2000, 3801.2000], abs=0.001
    )
    assert sim.calculate("income_support", 2017)[11:13] == pytest.approx(
        [3801.2000, 3801.2000], abs=0.001
    )
    # SR 2017/56. (£73.10 + £36.55 + £15.90) x 52.
    assert sim.calculate("esa_income", 2017)[13] == pytest.approx(6528.6000, abs=0.001)
