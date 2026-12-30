"""Statutory maternity and paternity pay worked out from entered facts.

Social Security Contributions and Benefits Act 1992 ss. 164 to 166 and Part 12ZA,
and Parts XII and XIIZA of the Northern Ireland Act: 90% of average weekly
earnings for six weeks, then the lower of that and the flat rate, for people
with 26 weeks in the job and earnings not less than the lower earnings limit.
Each weekly payment is rounded up to a penny (SI 1986/1960 reg. 28, SI 2002/2818
reg. 4).
"""

import numpy as np
import pandas as pd
import pytest
from policyengine_core.reforms import Reform
from policyengine_core.variables import Variable

from policyengine_uk import Simulation
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.utils.scenario import Scenario

# Flat weekly rate and lower earnings limit: SI 1986/1960 reg. 6, SI 2002/2818
# reg. 2 and SI 2001/1004 reg. 10 as in force in each tax year.
RATES = {
    2015: (139.58, 112),
    2016: (139.58, 112),
    2017: (140.98, 113),
    2018: (145.18, 116),
    2019: (148.68, 118),
    2020: (151.20, 120),
    2021: (151.97, 120),
    2022: (156.66, 123),
    2023: (172.48, 123),
    2024: (184.03, 123),
    2025: (187.18, 125),
    2026: (194.32, 129),
}
NATIONS = ("LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND")
SMP = "statutory_maternity_pay"
SPP = "statutory_paternity_pay"


def mother(earnings, first=6, later=33, **inputs):
    return {
        "age": 32,
        f"{SMP}_average_weekly_earnings": earnings,
        f"{SMP}_continuous_employment": True,
        f"{SMP}_earnings_related_weeks": first,
        f"{SMP}_later_weeks": later,
        **inputs,
    }


def father(earnings, weeks=2, **inputs):
    return {
        "age": 34,
        f"{SPP}_average_weekly_earnings": earnings,
        f"{SPP}_continuous_employment": True,
        f"{SPP}_paid_weeks": weeks,
        **inputs,
    }


def simulate(year, homes, **options):
    # These examples qualify in the year simulated unless they specify another year.
    for _, families in homes:
        for family in families:
            for person in family:
                for pay in (SMP, SPP):
                    if pay + "_average_weekly_earnings" in person:
                        person.setdefault(pay + "_qualifying_year", year)
    return simulate_as_entered(year, homes, **options)


def simulate_as_entered(year, homes, **options):
    """Separate homes in one simulation: (region, [families of people])."""
    people, benunits, households = {}, {}, {}
    for h, (region, families) in enumerate(homes):
        home = []
        for b, family in enumerate(families):
            names = [f"person {h} {b} {i}" for i in range(len(family))]
            for name, inputs in zip(names, family):
                people[name] = {
                    key: value if isinstance(value, dict) else {year: value}
                    for key, value in inputs.items()
                }
            benunits[f"family {h} {b}"] = {"members": names}
            home += names
        households[f"home {h}"] = {"members": home, "region": {year: region}}
    situation = {"people": people, "benunits": benunits, "households": households}
    return Simulation(situation=situation, **options)


def values(simulation, variable, year):
    return np.asarray(simulation.calculate(variable, year), dtype=float).tolist()


def near(expected):
    # Yearly amounts are stored as 32-bit numbers.
    return pytest.approx(expected, abs=0.002)


def alone(people, region="LONDON"):
    return [(region, [[person]]) for person in people]


def test_a_full_maternity_pay_period():
    """2026-27 on £500 a week: 6 x £450 + 33 x £194.32 = £9,112.56. On £150:
    90% is £135, under the flat rate, for all 39 weeks: £5,265."""
    simulation = simulate(2026, alone([mother(500), mother(150)]))
    assert values(simulation, f"{SMP}_received", 2026) == near([9_112.56, 5_265])


@pytest.mark.parametrize("year", RATES)
def test_the_flat_rate_and_the_earnings_limit_of_each_year(year):
    flat, limit = RATES[year]
    homes = []
    for region in NATIONS:
        for earnings in (limit, limit - 0.01):
            homes.append((region, [[mother(earnings, 0, 1), father(1_000, 1)]]))
    simulation = simulate(year, homes)
    # 90% of the limit is a whole number of tenths of a pound: no rounding.
    exact = pytest.approx([limit * 0.9, 0, 0, 0] * 4, abs=0.002)
    assert values(simulation, f"{SMP}_received", year) == exact
    assert values(simulation, f"{SPP}_received", year) == near([0, flat] * 8)


def test_exact_edges_and_inputs_that_pay_nothing():
    """2026-27. 90% of £215.91 is £194.319, rounded up to £194.32, the flat
    rate. 90% of £200.01 is £180.009: £180.01 a week."""
    people = [
        father(215.91, 1),
        father(200.01, 2),
        father(500, 7),  # Two weeks at most.
        father(500, 3 / 7),  # £194.32 x 3 / 7 = £83.28.
        father(500, 0),
        father(500, -1),
        father(0),
        father(-500),
        father(500, **{f"{SPP}_continuous_employment": False}),
    ]
    simulation = simulate(2026, alone(people))
    assert values(simulation, f"{SPP}_received", 2026) == near(
        [194.32, 360.02, 388.64, 83.28, 0, 0, 0, 0, 0]
    )
    # Only six weeks are paid at 90%, and 33 after them.
    simulation = simulate(2026, alone([mother(500, 9, 0), mother(500, 0, 50)]))
    assert values(simulation, f"{SMP}_received", 2026) == near([2_700, 6_412.56])


def test_the_limit_of_the_year_the_person_qualified_in():
    """£125 a week was enough in 2025-26 and isn't in 2026-27, when the limit
    is £129. A year after the pay counts as the pay's own year."""
    key = f"{SMP}_qualifying_year"
    people = [mother(125, 1, 0, **{key: y}) for y in (2025, 0, 2026, 2030)]
    simulation = simulate(2026, alone(people))
    assert values(simulation, f"{SMP}_received", 2026) == near([112.5, 0, 0, 0])


def test_an_entered_amount_wins_for_that_person_only():
    entered = mother(500, **{SMP: 1_000})
    homes = [("LONDON", [[entered, mother(500)], [mother(500)]])]
    homes += [("WALES", [[mother(500)]]), ("WALES", [[{"age": 40, SMP: 700}]])]
    simulation = simulate(2026, homes)
    assert values(simulation, f"{SMP}_received", 2026) == near(
        [1_000, 9_112.56, 9_112.56, 9_112.56, 700]
    )


RESULTS = (
    "household_net_income",
    "income_tax",
    "national_insurance",
    "universal_credit",
    "child_benefit",
    "housing_benefit",
    "gov_balance",
    "hbai_household_net_income",
)


@pytest.mark.parametrize("year", (2015, 2021, 2026))
def test_the_calculated_amount_counts_like_the_same_amount_entered(year):
    """Tax, National Insurance and Universal Credit read it, and read it once."""
    flat = RATES[year][0]
    maternity = 6 * 450 + 33 * flat
    baby = {"age": 0}
    calculated, entered = [], []
    for region in NATIONS:
        for wage in (0, 9_000, 45_000):
            pay = {"employment_income": wage}
            calculated.append((region, [[mother(500, **pay), father(900), baby]]))
            entered.append(
                (
                    region,
                    [
                        [
                            {"age": 32, SMP: maternity, **pay},
                            {"age": 34, SPP: 2 * flat},
                            baby,
                        ]
                    ],
                )
            )
    left, right = simulate(year, calculated), simulate(year, entered)
    for variable in RESULTS:
        assert values(left, variable, year) == pytest.approx(
            values(right, variable, year), abs=0.01
        ), variable


def test_a_mothers_tax_and_net_income():
    """2026-27, London, £12,000 of pay and £9,112.56 of maternity pay. Tax is
    20% of £21,112.56 less £12,570, and National Insurance 8% of the same."""
    simulation = simulate(
        2026, alone([mother(500, employment_income=12_000), mother(500, 0, 0)])
    )
    tax = 0.2 * (21_112.56 - 12_570)
    assert values(simulation, "income_tax", 2026)[0] == pytest.approx(tax, abs=0.5)
    assert values(simulation, "ni_class_1_employee", 2026)[0] == pytest.approx(
        0.08 * (21_112.56 - 12_570), abs=1
    )
    assert values(simulation, "employment_benefits", 2026) == near([9_112.56, 0])


def test_other_households_keep_their_results():
    neighbour = ("SCOTLAND", [[{"age": 40, "employment_income": 21_000}, {"age": 3}]])
    reporter = ("WALES", [[{"age": 30, SMP: 4_000}, {"age": 0}]])
    expected = simulate(2026, [neighbour, reporter])
    beside = simulate(2026, [neighbour, reporter, ("LONDON", [[mother(500)]])])
    for variable in RESULTS:
        assert values(beside, variable, 2026)[:2] == near(
            values(expected, variable, 2026)[:2]
        ), variable


def test_the_weeks_are_paid_once():
    """The facts stay for the next year, and the weeks don't. The rest of the
    same leave is entered as next year's weeks."""
    person = mother(
        500, 6, 10, statutory_maternity_pay_qualifying_year={2025: 2025, 2026: 2025}
    )
    person[f"{SMP}_later_weeks"] = {2025: 10, 2026: 23}
    person[f"{SMP}_earnings_related_weeks"] = {2025: 6}
    simulation = simulate(2025, alone([person]))
    paid = [values(simulation, f"{SMP}_received", y)[0] for y in (2025, 2026, 2027)]
    assert paid == near([2_700 + 1_871.80, 23 * 194.32, 0])


def test_earlier_pay_expires_and_only_current_facts_pay():
    """£5,000 entered for 2025-26 only, and the facts for 2026-27. Without
    facts or a current amount the second person receives nothing."""
    person = mother(500, statutory_maternity_pay_qualifying_year={2026: 2026})
    for weeks in ("earnings_related_weeks", "later_weeks"):
        person[f"{SMP}_{weeks}"] = {2026: person[f"{SMP}_{weeks}"]}
    simulation = simulate(
        2025, alone([{**person, SMP: 5_000}, {"age": 30, SMP: 5_000}])
    )
    assert values(simulation, f"{SMP}_received", 2025) == near([5_000, 5_000])
    first, second = values(simulation, f"{SMP}_received", 2026)
    assert first == near(9_112.56)
    assert second == values(simulation, SMP, 2026)[1] == 0
    # £100 a week is under the lower earnings limit, so this year's weeks pay nil.
    person[f"{SMP}_average_weekly_earnings"] = 100
    simulation = simulate(2025, alone([{**person, SMP: 5_000}]))
    assert values(simulation, f"{SMP}_received", 2026) == [0]


def test_a_reforms_own_formula_decides_the_pay():
    class hundred_pounds_a_year_of_age(Reform):
        def apply(self):
            class statutory_maternity_pay(Variable):
                value_type = float
                entity = self.variables[SMP].entity
                definition_period = "year"
                label = "Statutory maternity pay"

                def formula(person, period, parameters):
                    return person("age", period) * 100

            self.update_variable(statutory_maternity_pay)

    simulation = simulate(
        2026, alone([mother(500)]), reform=hundred_pounds_a_year_of_age
    )
    assert values(simulation, f"{SMP}_received", 2026) == [3_200]


def test_abolishing_the_pay_abolishes_the_calculated_amount():
    class abolish(Reform):
        def apply(self):
            self.neutralize_variable(SMP)

    simulation = simulate(
        2026, alone([mother(500), mother(500, **{SMP: 900})]), reform=abolish
    )
    assert values(simulation, f"{SMP}_received", 2026) == [0, 0]


def test_a_dataset_pays_the_weeks_once():
    """2025-26 on £500 a week: 6 x £450 + 33 x £187.18, and two weeks of
    paternity pay. Projected years repeat neither."""
    people = pd.DataFrame(
        {
            "person_id": [1, 2],
            SMP + "_qualifying_year": [2025, 0],
            SPP + "_qualifying_year": [0, 2025],
            "person_benunit_id": [1, 1],
            "person_household_id": [1, 1],
            **{
                key: [mother(500).get(key, 0), father(500).get(key, 0)]
                for key in {**mother(500), **father(500)}
            },
        }
    )
    dataset = UKSingleYearDataset(
        person=people,
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "region": ["LONDON"],
                "household_weight": [1.0],
                "council_tax": [0.0],
                "rent": [0.0],
                "tenure_type": ["RENT_PRIVATELY"],
            }
        ),
        fiscal_year=2025,
    )
    simulation = Simulation(dataset=dataset)
    for pay, amount in ((SMP, 2_700 + 33 * 187.18), (SPP, 2 * 187.18)):
        paid = [
            sum(values(simulation, f"{pay}_received", y)) for y in range(2025, 2029)
        ]
        assert paid == near([amount, 0, 0, 0])


def test_a_reform_to_the_rates():
    """A flat rate of £250 and 100% of earnings: 6 x £500 + 33 x £250."""
    changes = {
        "gov.hmrc.statutory_maternity_pay.flat_rate": {"2026": 250},
        "gov.hmrc.statutory_maternity_pay.earnings_share": {"2026": 1},
    }
    simulation = simulate(
        2026, alone([mother(500)]), scenario=Scenario(parameter_changes=changes)
    )
    assert values(simulation, f"{SMP}_received", 2026) == near([11_250])


def test_tax_credits_count_the_pay_worked_out():
    """2024-25, a lone parent on £15,000. At £500 a week the pay is 6 x £450 +
    33 x £184.03 = £8,772.99. Tax credits leave out £100 for each of the 39
    weeks: £15,000 + £8,772.99 - £3,900 = £19,872.99, as with the amount entered.
    Six weeks alone are £2,700, less £600."""
    child = {"age": 0}
    pay = {"employment_income": 15_000}
    parents = [
        mother(500, **pay),
        {"age": 32, SMP: 8_772.99, **pay},
        mother(500, later=0, **pay),
        father(500, **pay),
        {"age": 34, **pay},
    ]
    simulation = simulate(2024, [("LONDON", [[parent, child]]) for parent in parents])
    income = simulation.calculate("tax_credits_current_year_income", 2024)
    # Two weeks of paternity pay: 2 x (£184.03 - £100) = £168.06.
    assert np.asarray(income, dtype=float) == pytest.approx(
        [19_872.99, 19_872.99, 17_100, 15_168.06, 15_000], abs=0.01
    )


@pytest.mark.parametrize("previous, current", [(16, 23), (33, 1)])
def test_tax_credits_use_current_calculated_weeks(previous, current):
    parent = mother(500, 0, current, employment_income=15_000)
    parent[SMP] = {2023: 6 * 450 + (previous - 6) * 172.48}
    parent[f"{SMP}_weeks"] = {2023: previous}
    sim = simulate(2024, [("LONDON", [[parent, {"age": 0}]])])
    assert values(sim, f"{SMP}_received", 2024) == near([current * 184.03, 0])
    assert values(sim, "tax_credits_current_year_income", 2024) == near(
        [15_000 + current * (184.03 - 100)]
    )


def test_tax_credits_keep_entered_weeks_even_when_amount_matches():
    # The reported £450 covers two weeks, though one week at 90% also gives £450.
    parent = mother(500, 1, 0, **{SMP: 450, f"{SMP}_weeks": 2})
    sim = simulate(2024, alone([parent]))
    assert values(sim, "tax_credits_statutory_parental_pay", 2024) == near([250])


@pytest.mark.parametrize("payment, facts", [(SMP, mother), (SPP, father)])
def test_selective_reform_can_pay_zero(payment, facts):
    class selective(Reform):
        def apply(self):
            class replacement(Variable):
                value_type = float
                entity = self.variables[payment].entity
                definition_period = "year"
                label = "Selective parental pay"

                def formula(person, period, parameters):
                    return (person("age", period) >= 35) * 300

            replacement.__name__ = payment
            self.update_variable(replacement)

    sim = simulate(2026, alone([facts(500), facts(500, age=35)]), reform=selective)
    for name in (payment, f"{payment}_received", "employment_benefits"):
        assert values(sim, name, 2026) == [0, 300]


@pytest.mark.parametrize(
    "payment, parent", [(SMP, mother(126, 0, 1)), (SPP, father(126, 1))]
)
def test_early_birth_before_april(payment, parent):
    # March 2026 birth before the ordinary April qualifying week. The limit
    # immediately before the birth week was £125. One week paid after April.
    key = f"{payment}_qualifying_year"
    sim = simulate(2026, alone([{**parent, key: 2025}, {**parent, key: 2026}]))
    assert values(sim, f"{payment}_received", 2026) == near([113.40, 0])


def test_enter_actual_amount_for_april_rate_boundary():
    # SI 1986/1960 reg 6 on 6 April 2024, before the rise on 7 April.
    day = mother(500, 0, 1 / 7)
    sim = simulate(2024, alone([day, {**day, SMP: 24.64}]))
    assert values(sim, f"{SMP}_received", 2024) == near([26.29, 24.64])
