"""The Pensioner Cost of Living Payment, person by person (#3413).

SI 2022/813 and SI 2023/549 modify SI 2000/729 reg 2. In Northern Ireland
SR 2022/215 and SR 2023/85 modify SR 2000/91 reg 2. Both sets raise the
same amounts: a full £200 as £500, a full £300
as £600, a shared £100 as £250, a shared £200 as £350 and a shared £150 as
£300. So a full Winter Fuel Payment gains £300 and a shared one £150.
"""

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from policyengine_uk import Simulation

REGIONS = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
PAID_YEARS = [2022, 2023]
PAYMENT = "cost_of_living_pensioner_payment"


def on_credit(age):
    """A pensioner with no income of their own, so on Pension Credit."""
    return {"age": age}


def not_on_credit(age):
    return {
        "age": age,
        "state_pension_reported": 9_000,
        "private_pension_income": 25_000,
    }


def simulate(households, year, reform=None, facts=None):
    """households: lists of benefit units, each a list of people. Region i
    rotates through the four nations."""
    people, benunits, homes = {}, {}, {}
    for h, units in enumerate(households):
        members = []
        for u, unit in enumerate(units):
            names = [f"h{h}_{u}_{i}" for i in range(len(unit))]
            for name, person in zip(names, unit):
                people[name] = {key: {year: value} for key, value in person.items()}
            benunits[f"b{h}_{u}"] = {"members": names}
            members += names
        homes[f"h{h}"] = {
            "members": members,
            "region": {year: REGIONS[h % len(REGIONS)]},
            **{key: {year: value} for key, value in (facts or {}).items()},
        }
    return Simulation(
        situation={"people": people, "benunits": benunits, "households": homes},
        reform=reform,
    )


# Households, and what the regulations add for each person in turn.
CASES = {
    "one alone": ([[not_on_credit(70)]], [300]),
    "one alone on Pension Credit": ([[on_credit(70)]], [300]),
    "a couple": ([[not_on_credit(70), not_on_credit(71)]], [150, 150]),
    "a couple on Pension Credit": ([[on_credit(70), on_credit(70)]], [300]),
    "two unrelated on Pension Credit": ([[on_credit(70)], [on_credit(82)]], [300, 300]),
    "one on Pension Credit and one not": (
        [[on_credit(70)], [not_on_credit(70)]],
        [300, 150],
    ),
    "two unrelated who share": (
        [[{"age": 70, "private_pension_income": 30_000}]] * 2,
        [150, 150],
    ),
    "three who share": ([[not_on_credit(70)]] * 3, [150] * 3),
    "80 or over with a younger one": (
        [[not_on_credit(82)], [not_on_credit(70)]],
        [150, 150],
    ),
    "both 80 or over": ([[not_on_credit(82), not_on_credit(85)]], [150, 150]),
    "one pensioner and a working family": (
        [[not_on_credit(70)], [{"age": 40, "employment_income": 60_000}, {"age": 9}]],
        [300],
    ),
    "nobody old enough": ([[{"age": 40}]], []),
}


@pytest.mark.parametrize("year", PAID_YEARS)
@pytest.mark.parametrize("name", CASES)
def test_each_person_gets_what_the_regulations_add(name, year):
    units, amounts = CASES[name]
    simulation = simulate([units] * len(REGIONS), year)
    paid = simulation.calculate(PAYMENT, year)
    size = sum(len(unit) for unit in units)
    for nation in range(len(REGIONS)):
        mine = paid[nation * size : (nation + 1) * size]
        assert sorted(mine[mine > 0]) == pytest.approx(sorted(amounts))
    household = simulation.calculate("cost_of_living_support_payment", year)
    means_tested = simulation.calculate(
        "cost_of_living_means_tested_payment", year, map_to="household"
    )
    assert list(household - means_tested) == pytest.approx([sum(amounts)] * 4)


@pytest.mark.parametrize("year", PAID_YEARS)
def test_entered_awards_when_pension_credit_ended_before_september(year):
    younger = {"age": 70, "winter_fuel_payment": 100}
    older = {"age": 82, "winter_fuel_payment": 150}
    full = {"age": 70, "winter_fuel_payment": 200}
    mixed = {"age": 82, "winter_fuel_payment": 200}
    simulation = simulate(
        [
            [[younger], [younger]],
            [[younger, younger]],
            [[younger]] * 4,
            [[older], [older]],
            [[full], [mixed]],
            [[full], [full]],
        ],
        year,
    )
    assert list(simulation.calculate(PAYMENT, year)) == [150] * 10 + [
        300,
        150,
        300,
        300,
    ]
    means = 650 if year == 2022 else 900
    assert list(simulation.calculate("cost_of_living_support_payment", year)) == [
        2 * means + 300,
        means + 300,
        4 * means + 600,
        2 * means + 300,
        2 * means + 450,
        2 * means + 600,
    ]


@pytest.mark.parametrize("year", PAID_YEARS)
def test_one_or_both_shared_awards_entered(year):
    homes = []
    for age, amount in [(70, 100), (82, 150)]:
        recipient = dict(not_on_credit(age), winter_fuel_payment=amount)
        homes.extend(
            [
                [[recipient]],
                [[recipient, not_on_credit(age)]],
                [[recipient, recipient]],
            ]
        )
    simulation = simulate(homes, year)
    assert list(simulation.calculate(PAYMENT, year)) == [300, 300, 0, 150, 150] * 2
    assert (
        list(simulation.calculate("cost_of_living_support_payment", year)) == [300] * 6
    )


@pytest.mark.parametrize("year", PAID_YEARS)
@pytest.mark.parametrize("reason", ["long hospital stay", "prison", "care home"])
@pytest.mark.parametrize(
    "entry", ["winter_fuel_payment", "winter_fuel_payment_eligible"]
)
def test_one_nonrecipient(year, reason, entry):
    # The reason is not modelled. Supply the outcome for both people.
    values = (200, 0) if entry == "winter_fuel_payment" else (True, False)
    home = [[{**on_credit(70), entry: value}] for value in values]
    simulation = simulate([home], year)
    assert list(simulation.calculate(PAYMENT, year)) == [300, 0]
    means = 650 if year == 2022 else 900
    assert simulation.calculate("cost_of_living_support_payment", year)[0] == (
        2 * means + 300
    )


@pytest.mark.parametrize("year", PAID_YEARS)
def test_seven_recipients_with_and_without_qualifying_week_credit(year):
    person = on_credit(70)
    annual = simulate([[[person]] * 7], year)
    shared = simulate([[[dict(person, winter_fuel_payment=100)]] * 7], year)
    assert sum(annual.calculate(PAYMENT, year)) == 2_100
    assert sum(shared.calculate(PAYMENT, year)) == 1_050


def test_household_in_the_issue():
    # Two unrelated people on Pension Credit: £650 and £300 each in 2022-23.
    simulation = simulate([[[on_credit(70)], [on_credit(70)]]], 2022)
    payment = simulation.calculate("cost_of_living_support_payment", 2022)
    assert list(payment) == pytest.approx([2 * (650 + 300)])


@pytest.mark.parametrize("year", [*range(2015, 2022), 2024, 2025, 2026])
def test_no_other_year_pays_it(year):
    simulation = simulate([[[on_credit(70)], [not_on_credit(70)]]] * 4, year)
    assert not simulation.calculate(PAYMENT, year).any()


@pytest.mark.parametrize("allowance, expected", [(200, 300), (0, 0), (-50, 0)])
def test_a_household_payment_entered_without_a_recipient_counts_once(
    allowance, expected
):
    simulation = simulate(
        [[[{"age": 40, "employment_income": 60_000}]]],
        2022,
        facts={"winter_fuel_allowance": allowance},
    )
    payment = simulation.calculate("cost_of_living_support_payment", 2022)
    assert list(payment) == pytest.approx([expected])


@pytest.mark.parametrize("allowance", [200, 0])
@pytest.mark.parametrize("entered", [False, True])
def test_household_override_with_pension_age_members(allowance, entered):
    member = on_credit(70)
    if entered:
        member["winter_fuel_payment"] = 200
    simulation = simulate(
        [[[member]] * n for n in (2, 4)],
        2022,
        facts={"winter_fuel_allowance": allowance},
    )
    # A cached calculated award must not turn into a supplied award.
    simulation.calculate("winter_fuel_payment", 2022)
    per_person = 300 if entered and allowance else 0
    assert list(simulation.calculate(PAYMENT, 2022)) == [per_person] * 6
    fallback = 300 if allowance and not entered else 0
    assert list(simulation.calculate("cost_of_living_support_payment", 2022)) == [
        n * (650 + per_person) + fallback for n in (2, 4)
    ]


def test_a_nil_household_payment_overrides_the_members():
    simulation = simulate(
        [[[not_on_credit(70)]]], 2022, facts={"winter_fuel_allowance": 0}
    )
    assert simulation.calculate("cost_of_living_support_payment", 2022)[0] == 0


def test_unpaid_year_does_not_calculate_winter_fuel_payment():
    simulation = simulate(
        [[[on_credit(70)]]], 2024, facts={"winter_fuel_allowance": 200}
    )
    assert simulation.calculate("cost_of_living_support_payment", 2024)[0] == 0
    assert "winter_fuel_payment" not in simulation.get_known_variables()


def test_reforms_scale_and_abolish_it():
    path = "gov.treasury.cost_of_living_support.pensioners"
    units = [[on_credit(70)], [not_on_credit(70)]]
    raised = simulate([units], 2022, reform={f"{path}.amount": {"2022": 400}})
    assert list(raised.calculate(PAYMENT, 2022)) == pytest.approx([400, 200])
    # With nothing for people who share, a couple gets nothing at all.
    couple = [[not_on_credit(70), not_on_credit(70)]]
    unshared = simulate([couple], 2022, reform={f"{path}.shared_fraction": {"2022": 0}})
    assert unshared.calculate("cost_of_living_support_payment", 2022)[0] == 0
    ended = simulate([units], 2022, reform={f"{path}.amount": {"2022": 0}})
    assert not ended.calculate(PAYMENT, 2022).any()


@settings(
    max_examples=6,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
@given(
    year=st.sampled_from(PAID_YEARS),
    homes=st.lists(
        st.lists(st.tuples(st.booleans(), st.integers(20, 95)), min_size=1, max_size=4),
        min_size=4,
        max_size=16,
    ),
)
def test_it_follows_each_persons_winter_fuel_payment(year, homes):
    """Single people sharing homes: the raised payment is one of the
    regulations' amounts for the unraised one."""
    raised = {(200, True): 500, (300, True): 600}
    raised |= {(100, False): 250, (200, False): 350, (150, False): 300}
    households = [
        [[on_credit(age) if credit else not_on_credit(age)] for credit, age in home]
        for home in homes
    ]
    simulation = simulate(households, year)
    base = simulation.calculate("winter_fuel_payment", year)
    extra = simulation.calculate(PAYMENT, year)
    on_benefit = simulation.calculate(
        "is_on_winter_fuel_payment_relevant_benefit", year
    )
    index = 0
    for home in homes:
        people = range(index, index + len(home))
        index += len(home)
        recipients = [i for i in people if base[i] > 0]
        for i in people:
            if base[i] == 0:
                assert extra[i] == 0
                continue
            full = bool(on_benefit[i]) or len(recipients) == 1
            assert base[i] + extra[i] == raised[(int(base[i]), full)]
