"""A formula that asks whether an input was given answers for each household.

Several formulas take another route once an input is supplied. An unrelated
household's input must not move anyone else to that route. The amounts are
for a household simulated alone, worked out by hand from published rates.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.scenarios.uc_reform import add_universal_credit_reform


def simulate(year, *homes, **options):
    """Each home is (people's inputs, household inputs)."""
    situation = {"people": {}, "benunits": {}, "households": {}}

    def dated(inputs):
        return {
            name: value if isinstance(value, dict) else {year: value}
            for name, value in inputs.items()
        }

    for number, (people, household) in enumerate(homes):
        members = [f"person_{number}_{index}" for index in range(len(people))]
        situation["people"].update(zip(members, map(dated, people)))
        situation["benunits"][f"family_{number}"] = {"members": members}
        situation["households"][f"home_{number}"] = {
            "members": members,
            **dated(household),
        }
    return Simulation(situation=situation, **options)


def adult(**inputs):
    return {"age": 40, **inputs}


@pytest.mark.parametrize(
    "earnings, tax",
    [
        # (£60,000 - £50,270) x 40% + (£50,270 - £12,570) x 20%.
        (60_000, 11_432),
        (50_270, 7_540),
        (12_570, 0),
        (0, 0),
    ],
)
def test_neighbours_adjusted_net_income_leaves_income_tax_alone(earnings, tax):
    simulation = simulate(
        2026,
        ([adult(employment_income=earnings)], {}),
        ([adult(employment_income=30_000, adjusted_net_income=20_000)], {}),
    )
    # The neighbour is taxed on the £20,000 entered: £7,430 x 20%.
    assert simulation.calculate("income_tax", 2026).tolist() == pytest.approx(
        [tax, 1_486], abs=0.01
    )


def test_three_households_with_different_answers():
    simulation = simulate(
        2026,
        ([adult(employment_income=60_000)], {}),
        ([adult(adjusted_net_income=20_000)], {}),
        ([adult(employment_income=30_000, pays_welsh_income_tax=True)], {}),
    )
    assert simulation.calculate("net_income", 2026).tolist() == pytest.approx(
        [60_000, 20_000, 30_000]
    )
    assert simulation.calculate("pays_scottish_income_tax", 2026).tolist() == [
        False,
        False,
        False,
    ]


def test_neighbours_tax_nation_leaves_a_scottish_taxpayer_alone():
    # The neighbour lives in Scotland but is declared a Welsh taxpayer.
    simulation = simulate(
        2026,
        ([adult(employment_income=30_000)], {"region": "SCOTLAND"}),
        (
            [adult(employment_income=30_000, pays_welsh_income_tax=True)],
            {"region": "SCOTLAND"},
        ),
    )
    assert simulation.calculate("pays_scottish_income_tax", 2026).tolist() == [
        True,
        False,
    ]


@pytest.mark.parametrize("region", ["NORTH_EAST", "SCOTLAND", "NORTHERN_IRELAND"])
@pytest.mark.parametrize("trips", [0, 100])
def test_neighbours_bus_trips_leave_reported_spending_alone(region, trips):
    simulation = simulate(
        2026,
        ([adult()], {"region": region, "bus_fare_spending_reported": 500}),
        ([adult(other_local_bus_trips=trips)], {"region": region}),
    )
    assert simulation.calculate("person_bus_fare_spending", 2026)[0] == pytest.approx(
        500, abs=0.01
    )


COUPLE = [
    adult(employment_income=30_000),
    dict(age=38),
]


@pytest.mark.parametrize(
    "given",
    [
        dict(marriage_allowance_relinquished=0),
        dict(marriage_allowance=0),
        dict(marriage_allowance_tax_reduction=100),
        dict(makes_marriage_allowance_election=False),
        dict(personal_allowance=0),
        dict(allowances=0),
        dict(trading_loss=-5),
    ],
    ids=lambda given: next(iter(given)),
)
def test_neighbours_tax_inputs_leave_the_marriage_allowance_alone(given):
    # £17,430 x 20%, less 20% of the £1,260 the partner gives up.
    simulation = simulate(2026, (COUPLE, {}), ([adult(**given)], {}))
    assert simulation.calculate("income_tax", 2026)[:2].tolist() == pytest.approx(
        [3_486 - 252, 0], abs=0.01
    )


PARENTS = [adult(employment_income=20_000), dict(age=39, employment_income=15_000)]


@pytest.mark.parametrize("year", [2015, 2019, 2023, 2026])
@pytest.mark.parametrize(
    "region", ["NORTH_EAST", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
)
def test_household_matches_itself_alone(year, region):
    home = (PARENTS + [dict(age=3), dict(age=9)], {"region": region, "rent": 6_000})
    neighbour = (
        [
            adult(
                adjusted_net_income=-10,
                receives_carers_allowance=True,
                trading_loss=500,
                self_employment_income=0,
            ),
            dict(
                age=3,
                universal_childcare_entitlement=100,
                targeted_childcare_entitlement=0,
                extended_childcare_entitlement_total_per_child=0,
            ),
        ],
        {"region": region, "tenure_type": "OWNED_OUTRIGHT"},
    )
    alone, beside = simulate(year, home), simulate(year, home, neighbour)
    for name in (
        "net_income",
        "income_tax",
        "national_insurance",
        "universal_childcare_entitlement",
        "extended_childcare_entitlement",
        "universal_credit",
        "household_net_income",
    ):
        expected = alone.calculate(name, year)
        actual = np.asarray(beside.calculate(name, year))[: len(expected)]
        assert actual.tolist() == pytest.approx(expected.tolist(), abs=0.01), name


def test_a_reform_applies_on_both_routes():
    reform = {
        "gov.hmrc.income_tax.allowances.personal_allowance.amount": {
            "2026-01-01.2026-12-31": 10_000
        }
    }
    simulation = simulate(
        2026,
        ([adult(employment_income=30_000)], {}),
        ([adult(adjusted_net_income=20_000)], {}),
        reform=reform,
    )
    assert simulation.calculate("income_tax", 2026).tolist() == pytest.approx(
        [4_000, 2_000], abs=0.01
    )


def test_a_marker_for_not_reported_is_not_uprated():
    situation = {
        "people": {name: {"age": {2026: 40}} for name in "ab"},
        "benunits": {
            "a": {"members": ["a"]},
            "b": {"members": ["b"], "benunit_reported_capital": {2025: 100}},
        },
        "households": {name: {"members": [name]} for name in "ab"},
    }
    capital = Simulation(situation=situation).calculate(
        "benunit_reported_capital", 2026
    )
    assert capital[0] == -1
    assert capital[1] > 100


def test_a_neighbour_enrolled_every_year_leaves_an_early_enrolment():
    # More years than core lets a variable look back through itself.
    simulation = simulate(
        2026,
        ([adult(current_education={2010: "TERTIARY"})], {}),
        ([adult(current_education={y: "PRIMARY" for y in range(2010, 2027)})], {}),
        ([adult()], {}),
    )
    assert simulation.calculate("current_education", 2026).tolist() == [
        "TERTIARY",
        "PRIMARY",
        "NOT_IN_EDUCATION",
    ]


@pytest.mark.parametrize("allowances", [0, 20_000])
@pytest.mark.parametrize("relinquished", [None, 1_260])
def test_neighbours_allowances_leave_a_full_transfer_alone(allowances, relinquished):
    prefix = "gov.contrib.cps.marriage_tax_reforms.expanded_ma."
    reform = {
        prefix + "remove_income_condition": {"2026-01-01.2026-12-31": True},
        prefix + "ma_rate": {"2026-01-01.2026-12-31": 1},
    }
    lower = dict(age=38, employment_income=4_000)
    if relinquished is not None:
        lower["marriage_allowance_relinquished"] = relinquished
    couple = ([adult(employment_income=60_000), lower], {})
    other = ([adult(employment_income=25_000, allowances=allowances)], {})
    alone = simulate(2026, couple, reform=reform)
    beside = simulate(2026, couple, other, reform=reform)
    for name in ("income_tax", "household_net_income"):
        expected = alone.calculate(name, 2026).tolist()
        assert beside.calculate(name, 2026)[: len(expected)].tolist() == pytest.approx(
            expected, abs=0.01
        )


def test_each_bereaved_persons_own_initial_payment():
    def bereaved(year, rate):
        return (
            [
                adult(
                    bsp_initial_payment_year={year: 2026},
                    bsp_initial_payment_rate={year: rate},
                    bsp_add_calculated_award=True,
                )
            ],
            {},
        )

    simulation = simulate(2026, bereaved(2025, "HIGHER"), bereaved(2026, "STANDARD"))
    assert simulation.calculate("bsp", 2026).tolist() == [3_500, 2_500]


def test_each_household_keeps_the_rental_area_of_its_own_region():
    renting = {"rent": 9_000, "tenure_type": "RENT_PRIVATELY"}
    wales = ([adult()], {"region": {2024: "WALES"}, **renting})
    simulation = simulate(2026, wales, ([adult()], {"region": "LONDON"}))
    alone = simulate(2026, wales)
    assert simulation.calculate("brma", 2026)[0] == "CARDIFF"
    assert simulation.calculate("LHA_cap", 2026)[0] == pytest.approx(
        alone.calculate("LHA_cap", 2026)[0]
    )


def test_a_neighbours_pension_split_leaves_another_pension_alone():
    pensioner = ([dict(age=75, state_pension_reported=9_000)], {})
    split = dict(state_pension_flat_share=0.5, state_pension_addon_weekly_base=20)
    other = ([dict(age=75, state_pension_reported=8_000, **split)], {})
    alone, beside = simulate(2026, pensioner), simulate(2026, pensioner, other)
    for name in (
        "state_pension",
        "state_pension_flat_share",
        "additional_state_pension",
        "household_net_income",
    ):
        assert beside.calculate(name, 2026)[0] == pytest.approx(
            alone.calculate(name, 2026)[0], abs=1e-4
        ), name
    assert beside.calculate("state_pension_flat_share", 2026)[1] == 0.5


@pytest.mark.parametrize("component", ["basic", "new", "additional"])
def test_a_neighbours_pension_component_leaves_a_split_alone(component):
    # Half of the 2026-27 basic pension of £184.90 a week, and £60 on top.
    # The reform pays half of £250 a week, and still £60.
    weekly = 184.90 / 2 + 60
    home = dict(
        age=75,
        state_pension_type="BASIC",
        state_pension_reported=weekly * 52,
        state_pension_flat_share=0.5,
        state_pension_addon_weekly_base=60,
        state_pension_split_type="BASIC",
    )
    neighbour = {"age": 75, f"{component}_state_pension": 1_000}
    simulation = simulate(
        2026,
        ([home], {}),
        ([neighbour], {}),
        reform={
            "gov.dwp.state_pension.basic_state_pension.amount": {
                "2026-01-01.2026-12-31": 250
            }
        },
    )
    assert simulation.calculate("state_pension", 2026).tolist() == pytest.approx(
        [(125 + 60) * 52, 1_000], abs=0.01
    )


@pytest.mark.parametrize(
    "own, next_door",
    [("total", "detail"), ("detail", "total")],
)
@pytest.mark.parametrize("year", [2025, 2026])
def test_isa_interest_grows_from_the_households_own_input(own, next_door, year):
    # £1,000 of ISA interest in 2025 grows by 3.02% in 2026.
    names = dict(
        total="individual_savings_account_interest_income",
        detail="non_cash_isa_cash_interest",
    )
    simulation = simulate(
        2026,
        ([adult(**{names[own]: {2025: 1_000}})], {}),
        ([adult(**{names[next_door]: {year: 5}})], {}),
    )
    assert simulation.calculate("tax_free_savings_income", 2026)[0] == pytest.approx(
        1_030.2, abs=0.01
    )


def test_isa_interest_beside_a_household_with_none():
    # The formula gives nothing for the last household, which must not undo
    # what it gives the first. £1,000 in 2024 is 2.76% less in 2025 and then
    # grows by 3.02%.
    total = "individual_savings_account_interest_income"
    simulation = simulate(
        2026,
        ([adult(**{total: {2024: 1_000}})], {}),
        ([adult(non_cash_isa_cash_interest={2025: 5})], {}),
        ([adult(**{total: {2023: 7, 2026: 9}})], {}),
        ([adult()], {}),
    )
    assert simulation.calculate(total, 2026).tolist() == pytest.approx(
        [1_000 * 0.9724 * 1.0302, 5 * 1.0302, 9, 0], abs=0.02
    )


def test_neighbours_benefit_cap_totals_leave_housing_benefit_alone():
    # A council tenant of 82 whose Pension Credit passports the whole rent.
    def dated(**inputs):
        return {name: {2026: value} for name, value in inputs.items()}

    situation = {
        "people": {
            "old": dated(age=82, state_pension_reported=9_000),
            "other": dated(
                age=40, housing_benefit_individual_non_dep_deduction_eligible=True
            ),
        },
        "benunits": {
            "old": {"members": ["old"]},
            "other": {
                "members": ["other"],
                **dated(
                    benefit_cap_welfare_benefits=1_000,
                    housing_benefit_pre_benefit_cap=400,
                ),
            },
        },
        "households": {
            "old": {
                "members": ["old"],
                **dated(region="WALES", tenure_type="RENT_FROM_COUNCIL", rent=5_200),
            },
            "other": {"members": ["other"]},
        },
    }
    simulation = Simulation(situation=situation)
    # Council Tax Reduction first: it reads Universal Credit before the cap.
    simulation.calculate("council_tax_benefit", 2026)
    assert simulation.calculate("housing_benefit", 2026)[0] == pytest.approx(5_200)
    assert simulation.calculate("uc_benefit_cap_welfare_benefits", 2026)[1] == 600


BEREAVED = dict(
    bsp_add_calculated_award={2025: True},
    bsp_standard_instalments={2025: 0},
    bsp_higher_instalments={2025: 4},
    bsp_instalments_received_before_year={2025: 0},
)
# Every count given again for 2026, or one of them only.
COUNTS = [name for name in BEREAVED if name != "bsp_add_calculated_award"]


@pytest.mark.parametrize("region", ["NORTH_EAST", "NORTHERN_IRELAND"])
@pytest.mark.parametrize("entered", [COUNTS] + [[name] for name in COUNTS])
@pytest.mark.parametrize("first", [True, False], ids=["first", "second"])
def test_instalments_of_one_year_are_not_paid_again(region, entered, first):
    # Four higher instalments of £350 in 2025. Only the neighbour has an entry
    # for 2026: two more, after the four.
    more = dict(zip(COUNTS, (0, 2, 4)))
    neighbour = dict(BEREAVED)
    for name in entered:
        neighbour[name] = {**BEREAVED[name], 2026: more[name]}
    homes = [([adult(**BEREAVED)], {}), ([adult(**neighbour)], {})]
    homes = [(people, {"region": region}) for people, _ in homes]
    own, other = (0, 1) if first else (1, 0)
    simulation = simulate(2026, *(homes if first else homes[::-1]))
    for name in ("bsp_calculated", "bsp"):
        assert simulation.calculate(name, 2025).tolist() == [4 * 350] * 2
        paid = simulation.calculate(name, 2026)
        assert paid[own] == 0
        # All three counts are needed for a payment.
        assert paid[other] == (2 * 350 if entered == COUNTS else 0)


def test_a_formula_that_pays_a_years_own_entry_answers_household_by_household():
    # As #3217 does: weeks pay only in the year they are entered for.
    from policyengine_core.reforms import Reform

    from policyengine_uk.model_api import YEAR, Person, Variable
    from policyengine_uk.utils.supplied_inputs import is_supplied_input

    class jsa_contrib_calculated(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR
        defined_for = "jsa_contrib_use_assessed_award"

        def formula(person, period, parameters):
            name = "jsa_contrib_assessed_payable_weeks"
            weeks = person(name, period)
            if not is_supplied_input(person, name, period, weeks):
                return person.empty_array()
            p = parameters(period).gov.dwp.JSA.contrib
            return weeks * p.amount_over_25

    class weeks_paid_once(Reform):
        def apply(self):
            self.update_variable(jsa_contrib_calculated)

    def claimant(weeks):
        return [
            adult(
                jsa_contrib_use_assessed_award={2025: True},
                jsa_contrib_assessed_conditions_met={2025: True},
                would_claim_jsa_contrib={2025: True},
                jsa_contrib_assessed_payable_weeks=weeks,
            )
        ], {}

    simulation = simulate(
        2026,
        claimant({2025: 16, 2026: 10}),
        claimant({2025: 26}),
        claimant({2025: 26, 2026: 0}),
        reform=weeks_paid_once,
    )
    name = "jsa_contrib_calculated"
    # £92.05 a week in 2025-26 and £95.55 in 2026-27.
    assert simulation.calculate(name, 2025).tolist() == pytest.approx(
        [16 * 92.05, 26 * 92.05, 26 * 92.05], abs=0.01
    )
    assert simulation.calculate(name, 2026).tolist() == pytest.approx(
        [955.50, 0, 0], abs=0.01
    )


@pytest.mark.parametrize("first", [True, False], ids=["first", "second"])
def test_a_neighbours_enrolment_for_two_years_at_once(first):
    # The 17-year-old is at school by age in both years.
    homes = [
        ([{"age": {2025: 16, 2026: 17}}], {}),
        ([adult(current_education={"year:2025:2": "TERTIARY"})], {}),
    ]
    simulation = simulate(2026, *(homes if first else homes[::-1]))
    if not first:
        homes = homes[::-1]
    for year in (2026, 2025):
        together = simulation.calculate("current_education", year).tolist()
        alone = [
            simulate(2026, home).calculate("current_education", year)[0]
            for home in homes
        ]
        assert together == alone
        assert ("TERTIARY" in together) == (year == 2026)


def test_neighbours_income_subtotal_leaves_loan_interest_alone():
    """Plan 2 interest adds an income up in whole pence, unless its subtotal
    is entered. £38,212.49 is a penny under halfway between the thresholds."""
    reform = {"gov.hmrc.student_loans.interest_rates.rpi_to_march": {"2024": 0.064}}
    borrower = adult(
        student_loan_plan="PLAN_2",
        employment_income=34_426.71,
        private_pension_income=1_592.10,
        savings_interest_income=1_172.67,
        dividend_income=1_021.01,
    )
    subtotal = {"net_income_before_trade_loss_relief": 31_000}
    neighbour = adult(student_loan_plan="PLAN_2", **subtotal)

    def rates(*people):
        homes = [([person], {}) for person in people]
        simulation = simulate(2024, *homes, reform=reform)
        return simulation.calculate("plan_2_interest_rate", 2024).tolist()

    alone = rates(borrower) + rates(neighbour)
    # RPI of 6.4% and 1.5 points for income: 7.9%, less than the caps allow.
    assert alone[0] == pytest.approx(0.079, abs=1e-6)
    assert alone[1] < alone[0]
    assert rates(borrower, neighbour) == alone
    assert rates(neighbour, borrower) == alone[::-1]


@pytest.mark.parametrize("first", [True, False])
@pytest.mark.parametrize("entered", ["total_income", "taxable_dividend_income"])
@pytest.mark.parametrize("dividend, within", [(97.69, True), (97.70, False)])
def test_neighbours_total_leaves_a_penny_limit_alone(first, entered, dividend, within):
    """£33,756.94 + £112.19 + £1,015.42 + £17.76 + £97.69 is £35,000.00, the
    surcharge deferral's income limit. Stored in 32 bits it is £35,000.0078."""
    home = {
        "region": "LONDON",
        "tenure_type": "OWNED_OUTRIGHT",
        "main_residence_value": 2_300_000,
        "savings": 100_000,
    }
    at_the_limit = (
        [
            adult(
                employment_income=33_756.94,
                private_pension_income=112.19,
                property_income=1_015.42,
                savings_interest_income=17.76,
                dividend_income=dividend,
            )
        ],
        home,
    )
    neighbour = ([adult(employment_income=30_000, **{entered: 20_000})], home)
    homes = [at_the_limit, neighbour] if first else [neighbour, at_the_limit]
    eligible = simulate(2028, *homes).calculate(
        "high_value_council_tax_surcharge_deferral_eligible", 2028
    )
    assert eligible[0 if first else 1] == within


def test_neighbours_pay_leaves_carried_pay_without_a_bound():
    """Pay entered for 2025 grows to 2026 in fractions of a penny, so nothing
    bounds its distance from an entry. Pay entered for 2026 in whole pence is
    exact, and pay of £40,200.001 is held a tenth of a penny too low."""
    from policyengine_core.periods import period

    from policyengine_uk.utils.income_tax_allocation import _held_error

    pay = [{2025: 40_200}, {2026: 40_200}, {2026: 40_200.001}, {}]
    simulation = Simulation(
        situation={
            "people": {
                f"p{i}": {"age": {2026: 40}, "employment_income_before_lsr": entry}
                for i, entry in enumerate(pay)
            },
            "benunits": {f"b{i}": {"members": [f"p{i}"]} for i in range(4)},
            "households": {f"h{i}": {"members": [f"p{i}"]} for i in range(4)},
        }
    )
    bound = _held_error(
        simulation.persons,
        period(2026),
        simulation.tax_benefit_system.parameters("2026-04-30").gov.hmrc.income_tax,
        "employment_income_before_lsr",
        {},
    )
    assert bound.tolist() == pytest.approx([np.inf, 0, 0.001, 0], abs=1e-9)


# UC standard allowance from 25, 2026-27: £424.90 x 12. No Housing Benefit.
CAP_TOTAL = 424.90 * 12


def capped(**inputs):
    return {
        "people": [{"age": 42}],
        "family": {
            name: {2026: value if value is not None else CAP_TOTAL}
            for name, value in inputs.items()
        },
    }


def with_cap_entries(*homes):
    situation = {"people": {}, "benunits": {}, "households": {}}
    for number, home in enumerate(homes):
        members = [f"person_{number}_{i}" for i in range(len(home["people"]))]
        for name, person in zip(members, home["people"]):
            situation["people"][name] = {k: {2026: v} for k, v in person.items()}
        situation["benunits"][f"family_{number}"] = {
            "members": members,
            **home["family"],
        }
        situation["households"][f"home_{number}"] = {"members": members}
    return Simulation(situation=situation)


BOTH_TOTALS = capped(
    benefit_cap_welfare_benefits=None, uc_benefit_cap_welfare_benefits=None
)
TOTAL_AND_HOUSING_BENEFIT = capped(
    benefit_cap_welfare_benefits=None, housing_benefit_pre_benefit_cap=0
)
ONLY_THE_TOTAL = capped(benefit_cap_welfare_benefits=None)
WORKER = {"people": [{"age": 35, "employment_income": 24_000}], "family": {}}


@pytest.mark.parametrize("entered", [BOTH_TOTALS, TOTAL_AND_HOUSING_BENEFIT])
@pytest.mark.parametrize("worker_first", [True, False])
def test_neighbours_cap_totals_do_not_stop_a_worker(entered, worker_first):
    """The first run for the worker saw the neighbour's total without the
    neighbour's other entry, and raised that entry's error for both."""
    homes = [WORKER, entered] if worker_first else [entered, WORKER]
    step = 1 if worker_first else -1
    simulation = with_cap_entries(*homes)
    assert simulation.calculate("uc_benefit_cap_welfare_benefits", 2026)[
        ::step
    ].tolist() == pytest.approx([0, CAP_TOTAL], abs=0.01)
    alone = [
        with_cap_entries(home).calculate("household_net_income", 2026)[0]
        for home in homes
    ]
    assert simulation.calculate("household_net_income", 2026).tolist() == (
        pytest.approx(alone, abs=0.01)
    )


@pytest.mark.parametrize("beside", [[], [WORKER], [BOTH_TOTALS], [WORKER, WORKER]])
def test_an_incomplete_cap_total_still_stops(beside):
    """The error is the household's own, so it stands with any neighbour."""
    simulation = with_cap_entries(ONLY_THE_TOTAL, *beside)
    with pytest.raises(ValueError, match="housing_benefit_pre_benefit_cap"):
        simulation.calculate("uc_benefit_cap_welfare_benefits", 2026)


def with_health_elements(year, *homes, **options):
    """Single 40-year-olds: whether each is ill, and any element entered."""
    situation = {"people": {}, "benunits": {}, "households": {}}
    for number, (ill, entered) in enumerate(homes):
        situation["people"][f"person_{number}"] = {
            "age": {year: 40},
            "is_disabled_for_benefits": {year: ill},
        }
        situation["benunits"][f"family_{number}"] = {
            "members": [f"person_{number}"],
            **({} if entered is None else {"uc_LCWRA_element": {year: entered}}),
        }
        situation["households"][f"home_{number}"] = {"members": [f"person_{number}"]}
    return Simulation(situation=situation, **options)


# £429.80 a month for someone who already had the element, in 2026-27.
HEALTH_ELEMENT = 5_157.60
# £424.90 a month for a single person aged 25 or over.
STANDARD_ALLOWANCE = 5_098.80


@pytest.mark.parametrize("entered, paid", [(0, 0), (1_000, HEALTH_ELEMENT)])
@pytest.mark.parametrize("ill_first", [True, False])
def test_neighbours_health_element_leaves_an_ill_persons_alone(
    entered, paid, ill_first
):
    """The rebalancing restates an entered element at its own rates, and
    stored that for everyone: the ill person lost theirs."""
    homes = [(True, None), (False, entered), (False, None)]
    step = 1 if ill_first else -1
    simulation = with_health_elements(2026, *homes[::step])
    elements = np.array([HEALTH_ELEMENT, paid, 0])
    assert simulation.calculate("uc_LCWRA_element", 2026)[::step].tolist() == (
        pytest.approx(elements.tolist(), abs=0.01)
    )
    assert simulation.calculate("universal_credit", 2026)[::step].tolist() == (
        pytest.approx((elements + STANDARD_ALLOWANCE).tolist(), abs=0.01)
    )


@pytest.mark.parametrize(
    "year, reform",
    [
        (2015, None),
        (2025, None),
        (2026, None),
        (2028, None),
        (
            2026,
            {"gov.dwp.universal_credit.standard_allowance.amount.SINGLE_OLD": 500},
        ),
    ],
)
def test_neighbours_health_element_changes_nothing_in_any_year(year, reform):
    options = {} if reform is None else {"reform": reform}
    alone = with_health_elements(year, (True, None), **options)
    beside = with_health_elements(year, (True, None), (False, 0), **options)
    for name in ("uc_LCWRA_element", "universal_credit"):
        assert beside.calculate(name, year)[0] == pytest.approx(
            alone.calculate(name, year)[0], abs=0.01
        )
        assert beside.calculate(name, year + 1)[0] == pytest.approx(
            alone.calculate(name, year + 1)[0], abs=0.01
        )


@pytest.mark.parametrize("clone_system", [False, True])
def test_neighbours_health_element_on_a_branch(clone_system):
    """The branch reads the record of the simulation it was made from."""
    simulation = with_health_elements(2026, (True, None), (False, 0))
    branch = simulation.get_branch("again", clone_system=clone_system)
    add_universal_credit_reform(branch)
    assert branch.calculate("uc_LCWRA_element", 2026).tolist() == pytest.approx(
        [HEALTH_ELEMENT, 0], abs=0.01
    )


@pytest.mark.parametrize("beside", [False, True])
def test_neighbours_claimant_status_leaves_an_entered_element_alone(beside):
    """A new claimant in 2026 is still one in 2027, whatever a neighbour
    enters for 2027. The new claimants' rate is frozen at £217.26 a month."""
    status = "uc_receives_new_claimant_health_element"
    families = [{"uc_LCWRA_element": {2027: 1_000}, status: {2026: True}}]
    if beside:
        families.append({status: {2027: False}})
    simulation = Simulation(
        situation={
            "people": {
                f"person_{i}": {"age": {2026: 40}} for i in range(len(families))
            },
            "benunits": {
                f"family_{i}": {"members": [f"person_{i}"], **family}
                for i, family in enumerate(families)
            },
            "households": {
                f"home_{i}": {"members": [f"person_{i}"]} for i in range(len(families))
            },
        }
    )
    assert simulation.calculate("uc_LCWRA_element", 2027)[0] == pytest.approx(
        2_607.12, abs=0.01
    )
