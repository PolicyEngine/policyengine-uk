"""Pension-age Housing Benefit with reported tax in NI or beside a trade."""

import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_part_2_capital_income_properties import (
    LOCATIONS,
    NI_LOCATION,
    situation,
)
from policyengine_uk.tests.test_pension_age_hb_payroll import couple

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


def test_tax_on_counted_pay():
    cases = []
    for reverse in (False, True):
        carer = couple(
            ("SCOTLAND", "CITY_OF_EDINBURGH"),
            dict(
                private_pension_income=9_250,
                employment_income=5_000,
                employment_income_tax_paid=558.60,
                self_employment_income=100,
            ),
            reverse,
            9_500,
        )
        carer[1][0 if reverse else 1]["care_hours"] = 35
        cases.append(carer)
        for value in (9_999.99, 10_000, 10_000.01):
            cases.append(
                couple(
                    NI_LOCATION,
                    dict(
                        private_pension_income=13_570,
                        employment_income=3_000,
                        employment_income_tax_paid=700,
                        part_2_capital_income=1_000,
                        part_2_capital_income_in_private_pension=1_000,
                        part_2_capital_value=value,
                    ),
                    reverse,
                    13_000,
                )
            )
        for pay, tax in (
            (500, 200),
            (3_000, 600),
            (3_000, 1_000),
            (3_000, 1_400),
            (3_000, -1),
        ):
            cases.append(
                couple(
                    LOCATIONS[0],
                    dict(
                        private_pension_income=12_570,
                        employment_income=pay,
                        employment_income_tax_paid=tax,
                        self_employment_income=10,
                        benefits_in_kind=4_000,
                        part_2_capital_income=0,
                        part_2_capital_value=0,
                    ),
                    reverse,
                    13_000,
                )
            )
    sim = Simulation(situation=situation(2026, cases, rent=13_000))
    # Rent less 65% above £383.35 a week, plus £48.15 for a carer.
    # Edinburgh: £18,750 + £4,495.40 + £5,100 - £558.60 - £1,040
    # less the carer's tax (19% of £1,425.40 less £252).
    # Belfast: £25,570 + £3,000 - £700 - £86 - £520. Above £10,000
    # add £1,000 less £200 tax (SR 2006/406 Sch 6 para 25).
    # Maidstone: £25,570 - £86 plus net pay and £10 profit above £520.
    # Regs 35-36 exclude the car. PAYE includes £0, £400 or £800 on it.
    expected = [
        10_211.5170,
        8_235.6300,
        8_235.6300,
        7_715.6300,
        9_392.6300,
        8_164.1300,
        8_424.1300,
        8_684.1300,
        8_684.1300,  # Default report (-1) keeps 20% of £7,000.
    ]
    assert sim.calculate("housing_benefit", 2026) == pytest.approx(
        expected * 2, abs=0.001
    )


def test_car_that_withdraws_the_personal_allowance():
    cases = [
        couple(
            NI_LOCATION,
            dict(
                private_pension_income=16_500,
                employment_income=500,
                employment_income_tax_paid=200,
                benefits_in_kind=car,
                part_2_capital_income=0,
                part_2_capital_value=0,
            ),
            reverse,
            9_000,
        )
        for reverse in (False, True)
        for car in (93_000, 120_000)
    ]
    sim = Simulation(situation=situation(2026, cases, rent=13_000))
    # The car is no income here, but ITA 2007 s 35 still counts it. Income of
    # £110,000 leaves an allowance of £7,570, and £137,000 leaves none.
    # Without £500 pay, s 35 restores £250 in the first case only.
    # The car still counts for the taper. Pension tax is 20% of £8,680
    # or £16,500. Pay adds £150 or £100 of tax, below the £200 withheld.
    # The £300 net fits under £520. Including the partner's £9,000 gives
    # £25,500 - £1,736 = £23,764 or £25,500 - £3,300 = £22,200.
    # Rent less 65% of the part above £383.35 a week.
    assert sim.calculate("housing_benefit", 2026) == pytest.approx(
        [10_510.6300, 11_527.2300] * 2, abs=0.001
    )
