"""The pensioner Council Tax Reduction deduction where a trade, a carers'
supplement or other households stand beside the pay (SI 2012/2885 Sch 1 para
17(13), WSI 2013/3029 Sch 1 para 11(13), SSI 2012/319 reg 31(12))."""

import pytest

from policyengine_uk import Simulation

DEDUCTION = "council_tax_reduction_tax_deduction"
OTHER_INCOME = "council_tax_reduction_income_tax_on_other_counted_income"
YEAR = 2026


def simulation(*homes, reform=None, **couple):
    """Each home is a region and the inputs of the people in it."""
    people, benunits, households = {}, {}, {}
    for number, (region, members) in enumerate(homes):
        names = [f"person_{number}_{place}" for place in range(len(members))]
        people.update(
            {
                name: {key: {YEAR: value} for key, value in inputs.items()}
                for name, inputs in zip(names, members)
            }
        )
        benunits[f"benunit_{number}"] = {
            "members": names,
            "is_married": {YEAR: len(names) > 1},
            **{key: {YEAR: value} for key, value in couple.items()},
        }
        households[f"household_{number}"] = {
            "members": names,
            "region": {YEAR: region},
            "council_tax": {YEAR: 2_000},
        }
    return Simulation(
        situation={"people": people, "benunits": benunits, "households": households},
        reform=reform,
    )


def couple_with_a_trade(dividends, pay=6_500):
    trader = {
        "age": 76,
        "state_pension_reported": 10_236,
        "employment_income_before_lsr": pay,
        "self_employment_income": 2_400,
    }
    investor = {
        "age": 76,
        "private_pension_income": 28_870,
        "dividend_income": dividends,
    }
    return "NORTH_WEST", [trader, investor]


@pytest.mark.parametrize(
    "dividends, deduction",
    [
        # £28,870 + £21,400 = £50,270, the most income a Marriage Allowance
        # allows. The couple would have one without pay or trade, so leaving out
        # the dividends changes no relief and the deduction is as before:
        # the pay above the trade, (£19,136 - £12,570) x 20% - (£12,636 -
        # £12,570) x 20% = £1,300, and (£28,870 - £12,570) x 20% - £252 = £3,008.
        (21_400, 4_308),
        # A penny more, and they have no Marriage Allowance. The counted pension
        # and pay bear (£16,736 - £12,570) x 20% + (£28,870 - £12,570) x 20%. The
        # profit bears no notional tax, because it is below the allowance.
        (21_400.01, 4_093.20),
        (31_000, 4_093.20),
    ],
)
def test_the_limit_beside_pay_leaves_out_the_tax_on_a_trade(dividends, deduction):
    sim = simulation(couple_with_a_trade(dividends))
    assert sim.calculate("pension_credit_self_employment_deductions", YEAR).sum() == 0
    assert sim.calculate(DEDUCTION, YEAR)[0] == pytest.approx(deduction, abs=0.02)


def test_the_same_couple_without_pay():
    """No limit applies without pay. The pension bears £3,260, and the couple has
    no Marriage Allowance."""
    sim = simulation(couple_with_a_trade(31_000, pay=0))
    assert sim.calculate(DEDUCTION, YEAR)[0] == pytest.approx(3_260, abs=0.02)


def test_a_carers_supplement_beside_pay_and_interest():
    """Scotland. The supplement adds £600 x 20% = £120 to the tax. Without the pay
    it would also use up £600 of the starting rate for savings, which the pay
    uses up anyway, so £120 is what it counts for there too.

    The pension alone bears (£15,000 - £12,570) x 19% = £461.70. The tax is
    £3,967 x 19% + £4,063 x 20% + £4,000 of interest x 20% = £2,366.33. Without
    the pay it is £461.70 + £1,430 of interest x 20% + £120 = £867.70. The pay
    bears the difference, £1,498.63."""
    carer = {
        "age": 72,
        "private_pension_income": 15_000,
        "employment_income_before_lsr": 5_000,
        "savings_interest_income": 5_000,
        "carers_allowance_supplement": 600,
    }
    sim = simulation(("SCOTLAND", [carer]))
    assert sim.calculate(OTHER_INCOME, YEAR)[0] == pytest.approx(461.70, abs=0.01)
    assert sim.calculate(DEDUCTION, YEAR)[0] == pytest.approx(1_960.33, abs=0.02)


def test_only_the_households_concerned_are_worked_out_again(monkeypatch):
    """The comparison runs for the pensioner with interest alone, and gives what
    it gives in a simulation of that home only."""
    interest = {
        "age": 72,
        "private_pension_income": 20_000,
        "savings_interest_income": 100_000,
    }
    pensioner = ("WALES", [interest])
    worker = ("NORTH_WEST", [{"age": 40, "employment_income_before_lsr": 30_000}])
    no_interest = ("SCOTLAND", [{"age": 72, "private_pension_income": 20_000}])
    sim = simulation(worker, pensioner, no_interest, worker)
    [formula] = sim.tax_benefit_system.variables[OTHER_INCOME].formulas.values()
    comparison = "tax_on_uncounted_income"
    original = formula.__globals__[comparison]
    counts = []

    def counted(person, *arguments):
        counts.append(person.count)
        return original(person, *arguments)

    monkeypatch.setitem(formula.__globals__, comparison, counted)
    together = sim.calculate(DEDUCTION, YEAR)
    assert counts == [1]
    # The allowance is £12,570 - (£120,000 - £100,000) / 2 = £2,570.
    assert together[1] == pytest.approx((20_000 - 2_570) * 0.2, abs=0.01)
    assert together[1] == simulation(pensioner).calculate(DEDUCTION, YEAR)[0]


def test_uncounted_interest_does_not_raise_a_married_couples_allowance():
    """Interest of £60,000 takes the husband's income to £80,000, so the
    allowance is at its minimum, £4,530, and saves £453 (ITA 2007 s. 46). The
    pension bears (£20,000 - £12,570) x 20% - £453 = £1,033. Without the interest
    the allowance would be £11,700 and the tax £316."""
    husband = {
        "age": 93,
        "gender": "MALE",
        "private_pension_income": 20_000,
        "savings_interest_income": 60_000,
    }
    wife = {"age": 88, "gender": "FEMALE"}
    sim = simulation(
        ("NORTH_WEST", [husband, wife]), claims_married_couples_allowance=True
    )
    assert sim.calculate("married_couples_allowance_from_claim", YEAR)[0] == 4_530
    assert sim.calculate(DEDUCTION, YEAR)[0] == pytest.approx(1_033, abs=0.01)


def test_a_pensioner_couple_reuses_the_tax_with_pay(monkeypatch):
    # Without the dividends the couple could transfer an allowance. Include
    # another home so the two comparisons use distinct household subsets.
    earner = {"age": 76, "employment_income": 6_500, "state_pension": 10_236}
    investor = {"age": 76, "private_pension_income": 28_870, "dividend_income": 31_000}
    sim = simulation(
        ("NORTH_WEST", [earner, investor]),
        ("WALES", [{"age": 40, "employment_income": 20_000}]),
    )
    tax = "income_tax_before_winter_fuel_payment_charge"
    formulas = sim.tax_benefit_system.variables[tax].formulas
    [(start, original)] = formulas.items()
    runs = []

    def record(person, period, parameters):
        runs.append(person.simulation.branch_name)
        return original(person, period, parameters)

    monkeypatch.setitem(formulas, start, record)
    deduction = sim.calculate(DEDUCTION, YEAR)
    # (£10,236 + £6,500 + £28,870 - 2 × £12,570) × 20%.
    assert deduction[0] == pytest.approx(4_093.20, abs=0.01)
    # Without wages, without earnings, held, free, and counted with pay.
    comparisons = [
        name for name in runs if name.startswith("means_test_adjusted_inputs")
    ]
    assert len(comparisons) <= 5, runs


def test_marriage_neutral_income_tax_beside_pay_and_interest():
    """The couple may share their income equally, but doesn't: apart, the starting
    rate for savings and the personal savings allowance cover all of the
    investor's interest. So the counted pension and pay bear (£34,000 + £900 -
    £12,570) x 20% = £4,466, all of the couple's tax."""
    earner = {
        "age": 70,
        "private_pension_income": 34_000,
        "employment_income_before_lsr": 900,
    }
    investor = {"age": 70, "savings_interest_income": 18_570}
    switch = "gov.contrib.cps.marriage_tax_reforms.marriage_neutral_it"
    sim = simulation(
        ("NORTH_WEST", [earner, investor]),
        reform={f"{switch}.neutralise_income_tax": {str(YEAR): True}},
    )
    assert sim.calculate("income_tax", YEAR).sum() == pytest.approx(4_466, abs=0.01)
    assert sim.calculate(DEDUCTION, YEAR)[0] == pytest.approx(4_466, abs=0.01)
