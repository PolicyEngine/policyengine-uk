"""Pension-age HB earnings limits, SI 2006/214 Sch 4 and SR 2006/406 Sch 5."""

import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_part_2_capital_income_properties import (
    HB_INCOME,
    LOCATIONS,
    NI_LOCATION,
    situation,
)

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
NET = "housing_benefit_net_earnings"
LIMIT = "housing_benefit_applied_standard_earnings_disregard"


def couple(location, worker, reverse=False, pension=15_570):
    people = [
        {"age": 72, **worker},
        {"age": 72, "private_pension_income": pension},
    ]
    return location, people[::-1] if reverse else people, 0, False


def test_pensioner_payroll_limits_housing_benefit():
    cases = []
    for source in (
        "statutory_sick_pay",
        "employment_income",
        "statutory_maternity_pay_received",
        "statutory_paternity_pay_received",
    ):
        for reverse in (False, True):
            for location, pay, trade, share in (
                (NI_LOCATION, 600, 0, 200),
                (LOCATIONS[0], 500, 100, 100),
            ):
                worker = {
                    source: pay,
                    "private_pension_income": 12_570,
                    "part_2_capital_income": share,
                    "part_2_capital_income_in_private_pension": share,
                    "part_2_capital_value": 10_000,
                    "self_employment_income": trade,
                    "employment_income_tax_paid": pay // 5,
                }
                cases.append(couple(location, worker, reverse))
    sim = Simulation(situation=situation(2026, cases, rent=13_000))
    # £600 - £120 or £500 - £100 + £100 untaxed profit. Both fit under
    # £10 x 52. Pensions total £28,140 less the tagged share and £600 tax.
    # Rent less 65% of counted income above £383.35 x 52.
    for name, expected in (
        (NET, [480.0000, 500.0000]),
        (LIMIT, [480.0000, 500.0000]),
        (HB_INCOME, [27_340.0000, 27_440.0000]),
        ("housing_benefit", [8_186.2300, 8_121.2300]),
    ):
        assert sim.calculate(name, 2026) == pytest.approx(expected * 8, abs=0.001)


@pytest.mark.parametrize("reverse", [False, True])
def test_tax_taken_from_a_small_wage_is_no_income(reverse):
    cases, expected = [], []
    for location, wage, tax, trade, pension, counted in (
        (LOCATIONS[0], 400, 80, 20, 10_000, 20_000),
        (NI_LOCATION, 400, 80, 0, 10_000, 20_000),
        (NI_LOCATION, 519.99, 104, 0, 10_000, 20_000),
        (NI_LOCATION, 520, 104, 0, 10_000, 20_000),
        (NI_LOCATION, 520.01, 104, 0, 10_000, 20_000),
        # The wage adds 20% of £130. £12,300 + £10,000 - £0 stays.
        (NI_LOCATION, 400, 80, 0, 12_300, 22_300),
    ):
        worker = dict(
            employment_income=wage,
            employment_income_tax_paid=tax,
            self_employment_income=trade,
            private_pension_income=pension,
        )
        cases.append(couple(location, worker, reverse, 10_000))
        expected.append(counted)
    inputs = situation(2026, cases, rent=13_000)
    # Without this the spouse on £10,000 transfers £1,260 to the worker.
    for name in ("p5_0", "p5_1"):
        inputs["people"][name]["makes_marriage_allowance_election"] = {2026: False}
    sim = Simulation(situation=inputs)
    # Regs 33(12) and 36(2)(a): only the two pensions count.
    assert sim.calculate(HB_INCOME, 2026) == pytest.approx(expected, abs=0.005)
    # £13,000 - 65% x (£20,000 - £383.35 x 52) = £12,957.23.
    assert sim.calculate("housing_benefit", 2026)[:5] == pytest.approx(
        [12_957.2300] * 5, abs=0.005
    )


@pytest.mark.parametrize("reverse", [False, True])
def test_couple_keeps_its_election_without_the_pay(reverse):
    rows = [
        # Location, worker's pension, trade, benefits in kind, payroll tax,
        # spouse's pension and counted income. Tax of £595.52 is all on the
        # wage of £3,000. The spouse owes 20% x £2,477.60 = £495.52.
        # £27,595.20 - £495.52 + £3,000 - £595.52 - £520.
        (NI_LOCATION, 12_547.60, 0, 0, 595.52, 15_047.60, 28_984.16),
        # £26,000 - £286 + £3,000 - £486 - £520.
        (NI_LOCATION, 12_000, 0, 0, 486, 14_000, 27_708),
        # The spouse transfers £1,260, which costs £247.52 and saves £252.
        # £26,095.20 - £247.52 + £3,000 - £543.52 - £520.
        (NI_LOCATION, 13_547.60, 0, 0, 543.52, 12_547.60, 27_784.16),
        # The first couple with £100 of trade profit, which bears no tax.
        (LOCATIONS[0], 12_547.60, 100, 0, 595.52, 15_047.60, 29_084.16),
        # 20% x (£3,000 + £4,000) = £1,400 is taken from the wage.
        # £25,570 - £86 + £3,000 - £1,400 - £520.
        (NI_LOCATION, 12_570, 0, 4_000, 1_400, 13_000, 26_564),
    ]
    cases = [
        couple(
            location,
            dict(
                private_pension_income=pension,
                employment_income=3_000,
                self_employment_income=trade,
                benefits_in_kind=car,
                employment_income_tax_paid=tax,
            ),
            reverse,
            spouse,
        )
        for location, pension, trade, car, tax, spouse, _ in rows
    ]
    sim = Simulation(situation=situation(2026, cases, rent=13_000))
    counted = [row[-1] for row in rows]
    assert sim.calculate(HB_INCOME, 2026) == pytest.approx(counted, abs=0.005)
    # £13,000 less 65% of counted income above £383.35 x 52.
    assert sim.calculate("housing_benefit", 2026) == pytest.approx(
        [7_117.5260, 7_947.0300, 7_897.5260, 7_052.5260, 8_690.6300], abs=0.005
    )


def test_trade_relief_before_april_2016():
    # Reg 40(1) then allowed £10,600 alone: 20% of £1,000 = £200.
    workers = [
        dict(
            employment_income=2_500,
            is_blind=True,
            claims_blind_persons_allowance=True,
        ),
        dict(employment_income=60, age=80),
    ]
    cases = [
        couple(
            LOCATIONS[0],
            {
                "employment_income_tax_paid": 0,
                "self_employment_income": 11_600,
                **worker,
            },
        )
        for worker in workers
    ]
    sim = Simulation(situation=situation(2015, cases))
    assert sim.calculate(NET, 2015) == pytest.approx(
        [13_900.0000, 11_460.0000], abs=0.001
    )


def test_payroll_boundaries_and_trade():
    cases = []
    for location in (*LOCATIONS, NI_LOCATION):
        for tax in (80.01, 80, 79.99, 0, 600.01):
            worker = dict(
                employment_income=600,
                employment_income_tax_paid=tax,
                trading_loss=100,
                private_pension_income=15_000,
            )
            cases.append(couple(location, worker))
    sim = Simulation(situation=situation(2026, cases))
    # A loss cannot offset pay. Tax cannot exhaust more than the wage.
    assert sim.calculate(NET, 2026) == pytest.approx(
        [519.9900, 520.0000, 520.0100, 600.0000, 0.0000] * 4, abs=0.001
    )
    assert sim.calculate(LIMIT, 2026) == pytest.approx(
        [519.9900, 520.0000, 520.0000, 520.0000, 0.0000] * 4, abs=0.001
    )


@pytest.mark.parametrize("report", [{}, {"employment_income_tax_paid": -1}])
def test_missing_payroll_keeps_estimate(report):
    cases = [
        couple(
            location,
            dict(
                private_pension_income=12_570,
                statutory_sick_pay=600 - trade,
                self_employment_income=trade,
                **report,
            ),
        )
        for location, trade in ((NI_LOCATION, 0), (LOCATIONS[0], 100))
    ]
    sim = Simulation(situation=situation(2026, cases))
    # Fallback allocates £600 / £13,170 of tax (£120 or £100) to earnings.
    assert sim.calculate(NET, 2026) == pytest.approx([594.5330, 595.4442], abs=0.001)


def test_tax_above_pay_cannot_reduce_trade_profit():
    # SI 2006/214 regs 39-40. On £13,570 profit, £1,000 above the
    # personal allowance bears £200 tax whatever the £600 wage bears.
    cases = [
        couple(
            location,
            dict(
                employment_income=600,
                employment_income_tax_paid=tax,
                self_employment_income=13_570,
            ),
        )
        for location in (*LOCATIONS, NI_LOCATION)
        for tax in (599.99, 600, 600.01)
    ]
    inputs = situation(2026, cases)
    # The full £12,570 assumes neither partner transfers any allowance.
    for person in inputs["people"].values():
        person["makes_marriage_allowance_election"] = {2026: False}
    sim = Simulation(situation=inputs)
    assert sim.calculate(NET, 2026) == pytest.approx(
        [13_370.0100, 13_370.0000, 13_370.0000] * 4, abs=0.001
    )
