"""Housing Benefit WTC reservation against an independent statutory oracle.

SI 2006/213 reg 27(1)-(2), Sch 4 para 17(1), (3), and Sch 5 para 56
select the earnings or WTC disregard before childcare. Qualifying earnings,
the standard and accommodation disregards, childcare and work conditions are
assessed inputs. The pension-age and Northern Ireland provisions apply the
same ordering.

For every generated family, the WTC disregard lies between zero and both
WTC and the additional disregard amount. The model never applies both the
additional earnings and WTC disregards, including when a dataset,
``set_input`` or a reform supplies or replaces the childcare deduction.
Childcare uses only the remaining earnings and credits, and assessed income
equals, and never falls below, the independent scalar legal calculation.
That calculation settles paragraph 17 by trying both outcomes, rather than
testing the whole capped charge, as the model's earnings and tax-credit limit
does; wherever the model calculates the deduction, the WTC that limit keeps
back equals the WTC disregard, which tests the deduction in force. Where
paragraph 56 does not apply, the model agrees with the previous
path, which a reform reproduces by neutralizing the new disregard. Supplying
the deduction the model calculates leaves every result unchanged, and so
does a reform that replaces the childcare deduction, its limit or the WTC
disregard with a formula that only calls the model's own.

The annual model uses 52 weeks, with the SI 2020/371 reg 5 temporary amount
in 2020 and no ongoing tax-credit awards from model year 2025. Accommodation
amounts are supplied as assessed inputs, so the properties cover the earnings
test's arithmetic in every year; in law the accommodation disregard (from 5
October 2026) and WTC (to 5 April 2025) coexist only under a reform that
keeps tax credits. test_housing_benefit_wtc_disregard_segments.py lets the
model date that disregard. Populations use core situations with independently
supplied income components; they never load a survey dataset or infer
tax-credit awards from those incomes.
"""

from functools import cache

import numpy as np
import pandas as pd
import pytest
from hypothesis import HealthCheck, example, given, settings
from hypothesis import strategies as st
from policyengine_core.parameters import Parameter, ParameterNode
from policyengine_core.periods import period as period_
from policyengine_core.reforms import Reform
from policyengine_core.simulations import Simulation

from policyengine_uk import Simulation as UKSimulation
from policyengine_uk.data.dataset_schema import UKSingleYearDataset
from policyengine_uk.model_api import BenUnit, Variable, YEAR, min_
from policyengine_uk.system import system
from policyengine_uk.variables.gov.dwp.housing_benefit.applicable_income.housing_benefit_applicable_income_childcare_element import (
    hb_capped_childcare_charges,
)


TOLERANCE = 0.02
YEARS = (2018, 2020, 2021, 2024, 2025, 2026)
REGIONS = ("LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND")
PROPERTY_SETTINGS = settings(
    max_examples=5,
    derandomize=True,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
CHILDCARE = "housing_benefit_applicable_income_childcare_element"
LIMIT = "housing_benefit_childcare_earnings_limit"
ACCOMMODATION = "housing_benefit_specified_or_temporary_accommodation_disregard"
RENT = 10_400


def case(**overrides):
    result = dict(
        net=5_200,
        standard=1_300,
        accommodation=0,
        childcare=4_160,
        supplied=None,
        supplied_limit=None,
        children=1,
        wtc=100,
        ctc=0,
        other=0,
        worker=True,
        pension_age=False,
        region="LONDON",
        # Used only where the model dates the accommodation disregard.
        specified=False,
        applicable_amount=0,
    )
    result.update(overrides)
    return result


def pounds(maximum):
    return st.integers(0, maximum * 100).map(lambda pence: pence / 100)


@st.composite
def families(draw, supplied=False, supplied_limit=False):
    return case(
        net=draw(pounds(40_000)),
        standard=draw(st.sampled_from([260, 520, 1_040, 1_300])),
        accommodation=draw(st.one_of(st.just(0), pounds(6_500))),
        childcare=draw(pounds(25_000)),
        supplied=draw(pounds(25_000)) if supplied else None,
        supplied_limit=draw(pounds(25_000)) if supplied_limit else None,
        children=draw(st.integers(0, 2)),
        wtc=draw(pounds(10_000)),
        ctc=draw(pounds(10_000)),
        other=draw(pounds(20_000)),
        worker=draw(st.booleans()),
        pension_age=draw(st.booleans()),
        region=draw(st.sampled_from(REGIONS)),
    )


@st.composite
def populations(draw):
    # A dataset column or a set_input call supplies the deduction or its
    # limit for the whole population.
    supplied = draw(st.sampled_from([None, "deduction", "limit"]))
    return draw(
        st.lists(
            families(supplied == "deduction", supplied == "limit"),
            min_size=1,
            max_size=12,
        )
    )


POPULATIONS = populations()
SUPPLIED_POPULATIONS = st.one_of(
    st.lists(families(supplied=True), min_size=1, max_size=12),
    st.lists(families(supplied_limit=True), min_size=1, max_size=12),
)
EDGE_CASES = [
    case(),
    case(net=0),
    case(net=500, standard=260, childcare=0, children=0, wtc=2_000),
    case(wtc=2_000, ctc=500, childcare=6_000),
    case(wtc=0, ctc=2_000),
    case(worker=False),
    case(net=6_349.19, other=1_000),
    case(net=6_349.20, other=1_000),
    case(net=6_349.21, other=1_000),
    case(pension_age=True),
    case(children=2, childcare=25_000, wtc=10_000, ctc=10_000),
    case(net=2_000, standard=260, accommodation=1_000, childcare=0, wtc=1_000),
    case(net=2_000, standard=260, accommodation=6_000, childcare=0, wtc=1_000),
    case(net=8_000, accommodation=1_000, childcare=4_160, wtc=500),
    *(case(region=region) for region in REGIONS),
]
# The issue's family with and without the work condition and WTC: no WTC
# disregard can apply in the first three.
WITNESSES = [
    case(worker=False, wtc=0),
    case(worker=False),
    case(wtc=0),
    case(),
]


SUPPLIED_EDGE_CASES = [
    # Earnings cover a supplied nil deduction and the additional amount.
    case(supplied=0),
    case(supplied=3_900),
    case(supplied=4_160),
    case(net=6_349.20, supplied=4_160),
    case(net=6_349.19, supplied=4_160),
    case(net=2_000, standard=260, accommodation=1_000, childcare=0, supplied=0),
    case(net=2_000, standard=260, accommodation=500, childcare=0, supplied=0),
    case(childcare=25_000, children=2, supplied=100, wtc=5_000),
    case(worker=False, supplied=0),
]
SUPPLIED_LIMIT_EDGE_CASES = [
    # 8,000 >= 1,300 + 4,160 + 889.20: the deduction takes the capped
    # charge, not the larger limit, and para 17(1) applies.
    case(net=8_000, supplied_limit=10_000),
    case(supplied_limit=0),
    case(supplied_limit=4_000),
    case(net=6_349.20, supplied_limit=4_160),
    case(net=6_349.19, supplied_limit=9_000),
    case(net=2_000, standard=260, accommodation=1_000, childcare=0, supplied_limit=0),
    case(worker=False, supplied_limit=0),
]


def legal_components(unit, year, active=None):
    """Apply the regulations to scalar assessed inputs in annual pounds.
    Tax credits pay awards before model year 2025 unless ``active`` says
    otherwise."""
    active = year < 2025 if active is None else active
    net = unit["net"]
    standard = min(net, unit["standard"])
    # Sch 4 para 18 takes the earnings the other disregards leave.
    accommodation = min(unit["accommodation"], net - standard)
    cap = 15_600 if unit["children"] > 1 else 9_100 if unit["children"] else 0
    charge = min(unit["childcare"], cap)
    additional_amount = 1_929.20 if year == 2020 else 889.20
    earnings = net - standard - accommodation

    def deduction(reserve):
        if unit["supplied"] is not None:
            return unit["supplied"]
        # Reg 27(1)(c), (2): earnings, then the credits that remain after
        # the Sch 5 disregards.
        return min(charge, limit(reserve))

    def limit(reserve):
        if unit["supplied_limit"] is not None:
            return unit["supplied_limit"]
        if unit["supplied"] is not None:
            # A supplied deduction reads no limit, so the law sets none.
            return None
        return earnings + unit["wtc"] - reserve + unit["ctc"]

    def covers(reserve):
        # Sch 4 para 17(1), (3): the other disregards, the deductible
        # childcare and the additional amount, compared in statutory pence.
        return round(net * 100) >= round(
            (standard + accommodation + deduction(reserve) + additional_amount) * 100
        )

    # Sch 5 para 56 applies "except in a case which falls under" para 17(1).
    # Try para 17(1) with every credit available; where it fails, reserve
    # the WTC and check that the smaller credit pool keeps it failing.
    reserve = 0
    if unit["worker"] and active and not covers(0):
        reserve = min(unit["wtc"], additional_amount)
        assert not covers(reserve), "no consistent paragraph 17 outcome"
    additional = additional_amount if unit["worker"] and covers(reserve) else 0
    childcare = deduction(reserve)
    income = max(
        0,
        net
        + unit["wtc"]
        + unit["ctc"]
        + unit["other"]
        - standard
        - accommodation
        - additional
        - reserve
        - childcare,
    )
    return dict(
        childcare=childcare,
        reserve=reserve,
        earnings_disregard=standard + accommodation + additional,
        limit=limit(reserve),
        income=income,
    )


class without_wtc_reservation(Reform):
    """The previous path: no WTC disregard, and childcare draws on all WTC."""

    def apply(self):
        self.neutralize_variable("housing_benefit_wtc_disregard")


@pytest.fixture(scope="module", autouse=True)
def release_caches():
    yield
    forwarded.cache_clear()
    tax_credits_kept.cache_clear()
    model_replacement_outputs.cache_clear()


FORWARDED_VARIABLES = (CHILDCARE, LIMIT, "housing_benefit_wtc_disregard")


@cache
def forwarded(name, baseline=system):
    """``baseline`` under a reform that replaces the variable's formula with
    one that only calls the model's own."""
    original = system.get_variable(name).get_formula()

    class forwarded_variable(Variable):
        value_type = float
        entity = BenUnit
        definition_period = YEAR

        def formula(benunit, period, parameters):
            return original(benunit, period, parameters)

    forwarded_variable.__name__ = name

    class forward(Reform):
        def apply(self):
            self.update_variable(forwarded_variable)

    return forward(baseline)


def forwarded_systems(baseline=system):
    return {
        None: baseline,
        **{name: forwarded(name, baseline) for name in FORWARDED_VARIABLES},
    }


class keep_tax_credits(Reform):
    """Keep tax credits in 2026-27, so the two disregards coexist."""

    def apply(self):
        def modify(parameters):
            parameters.gov.dwp.tax_credits.active.update(
                period="year:2026:2", value=True
            )
            return parameters

        self.modify_parameters(modify)


@cache
def tax_credits_kept():
    return keep_tax_credits(system)


WTC_DISREGARD = "housing_benefit_wtc_disregard"
MODELLED = "housing_benefit_wtc_disregard_as_modelled"
TEST_PARAMETERS = "gov.housing_benefit_wtc_disregard_test"
# Ways a reform can have core compute the WTC disregard from another
# variable: a formula, or adds or subtracts, each listing the variable or
# naming a parameter that lists it.
COMPUTED_REPLACEMENTS = (
    "formula",
    "adds",
    "subtracts",
    "adds parameter",
    "subtracts parameter",
)


def add_test_parameters(**values):
    """A modify_parameters function that adds each dated value under
    ``TEST_PARAMETERS``."""

    def modify(parameters):
        node = ParameterNode(TEST_PARAMETERS, data={})
        for name, dated in values.items():
            node.add_child(
                name, Parameter(f"{TEST_PARAMETERS}.{name}", data={"values": dated})
            )
        parameters.gov.add_child(TEST_PARAMETERS.split(".")[-1], node)
        return parameters

    return modify


def computed_replacement(mode, baseline=system):
    """``baseline`` under a reform that adds ``MODELLED``, which runs the
    model's WTC disregard formula, and replaces the WTC disregard with a
    variable core computes from it, as ``mode`` names: a formula that reads
    it, or adds or subtracts. Subtracting reads the negated amount. Each
    test builds its own, so the systems don't stay in memory."""
    original = system.get_variable(WTC_DISREGARD).get_formula()
    sign = -1 if mode.startswith("subtracts") else 1
    names = f"{TEST_PARAMETERS}.names" if mode.endswith("parameter") else [MODELLED]

    class modelled(Variable):
        value_type = float
        entity = BenUnit
        label = "Housing Benefit WTC disregard as the model calculates it"
        definition_period = YEAR

        def formula(benunit, period, parameters):
            return sign * original(benunit, period, parameters)

    modelled.__name__ = MODELLED

    class replacement(Variable):
        value_type = float
        entity = BenUnit
        label = "Housing Benefit WTC disregard"
        definition_period = YEAR
        if mode == "formula":

            def formula(benunit, period, parameters):
                return benunit(MODELLED, period)

        elif mode.startswith("adds"):
            adds = names
        else:
            subtracts = names

    replacement.__name__ = WTC_DISREGARD

    class replace(Reform):
        def apply(self):
            self.modify_parameters(
                add_test_parameters(names={"2015-01-01": [MODELLED]})
            )
            self.add_variable(modelled)
            self.replace_variable(replacement)

    return replace(baseline)


def input_replacement(masked):
    """A reform that leaves the WTC disregard as an input, which core uprates
    by a fifth from 2023 to 2024. With ``masked`` it applies only where the
    childcare deduction is positive, so reading it reads the deduction."""

    class replacement(Variable):
        value_type = float
        entity = BenUnit
        label = "Housing Benefit WTC disregard"
        definition_period = YEAR
        uprating = f"{TEST_PARAMETERS}.uprating"
        if masked:
            defined_for = CHILDCARE

    replacement.__name__ = WTC_DISREGARD

    class replace(Reform):
        def apply(self):
            self.modify_parameters(
                add_test_parameters(uprating={"2023-01-01": 100, "2024-01-01": 120})
            )
            self.replace_variable(replacement)

    return replace(system)


def simulation(
    units,
    year,
    previous=False,
    tax_benefit_system=None,
    dated_accommodation=False,
    one_household=False,
):
    """Build the population. With ``dated_accommodation`` the model dates
    the accommodation disregard itself, and the population pays rent of
    ``RENT``; otherwise each unit supplies its annual accommodation amount.
    With ``one_household`` every unit lives in one household, in the first
    unit's region; otherwise each lives in its own."""
    for key in ("supplied", "supplied_limit"):
        supplied = [unit[key] is not None for unit in units]
        assert all(supplied) or not any(supplied), f"{key} for all or none"
    people, benunits, households = {}, {}, {}
    for index, unit in enumerate(units):
        adult = f"adult_{index}"
        # Pin every ordinary-income component independently of upstream
        # award/tax calculations, while the full HB income formula runs.
        zero_income = {
            variable: {year: 0}
            for variable in (
                "self_employment_income",
                "property_income_after_finance_costs",
                "carers_allowance",
                "carer_support_payment",
                "esa_contrib",
                "jsa_contrib",
                "state_pension",
                "maternity_allowance",
                "statutory_sick_pay",
                "statutory_maternity_pay",
                "statutory_paternity_pay",
                "iidb",
                "sda",
                "incapacity_benefit",
                "spousal_maintenance_income",
                "widowed_parents_allowance",
                "pension_contributions",
                "income_tax_before_winter_fuel_payment_charge",
                "national_insurance",
            )
        }
        people[adult] = {
            **zero_income,
            "age": {year: 70 if unit["pension_age"] else 40},
            "is_claimant_or_partner": {year: True},
            "employment_income": {year: unit["net"]},
            "private_pension_income": {year: unit["other"]},
            "childcare_expenses": {year: unit["childcare"]},
        }
        members = [adult]
        for child_index in range(unit["children"]):
            child = f"child_{index}_{child_index}"
            members.append(child)
            people[child] = {
                "age": {year: 8},
                "is_claimant_or_partner": {year: False},
                "is_child_or_young_person_for_legacy_benefits": {year: True},
            }
        benunits[f"family_{index}"] = {
            "members": members,
            "housing_benefit_net_earnings": {year: unit["net"]},
            "housing_benefit_special_earnings_disregard": {
                year: min(unit["net"], unit["standard"])
            },
            "housing_benefit_permitted_work_disregard": {year: 0},
            "housing_benefit_childcare_work_condition": {year: True},
            "housing_benefit_on_passporting_benefit": {year: False},
            "housing_benefit_pension_age_regulations_apply": {
                year: unit["pension_age"]
            },
            "in_receipt_of_guarantee_credit": {year: False},
            "in_receipt_of_savings_credit_only": {year: False},
            "meets_housing_benefit_additional_earnings_disregard_conditions": {
                year: unit["worker"]
            },
            "working_tax_credit": {year: unit["wtc"]},
            "child_tax_credit": {year: unit["ctc"]},
            # Preserve synthetic awards even after cessation to isolate the
            # active-scheme guard from the existing tax-credit formulas.
            "tax_credits": {year: unit["wtc"] + unit["ctc"]},
            "income_support": {year: 0},
            "claimant_or_partner_jsa_income": {year: 0},
            "claimant_or_partner_esa_income": {year: 0},
            "housing_benefit_tariff_income": {year: 0},
            "housing_benefit_maintenance_disregard": {year: 0},
            "housing_benefit_widowed_parents_allowance_income": {year: 0},
        }
        family = benunits[f"family_{index}"]
        if dated_accommodation:
            family.update(
                in_specified_or_temporary_accommodation={year: unit["specified"]},
                housing_benefit_applicable_amount={year: unit["applicable_amount"]},
                benunit_rent={year: RENT},
                LHA_eligible={year: False},
                housing_benefit_meals_deduction={year: 0},
                housing_benefit_non_dep_deductions={year: 0},
            )
        else:
            family[ACCOMMODATION] = {year: unit["accommodation"]}
        if unit["supplied"] is not None:
            family[CHILDCARE] = {year: unit["supplied"]}
        if unit["supplied_limit"] is not None:
            family[LIMIT] = {year: unit["supplied_limit"]}
        if one_household:
            household = households.setdefault(
                "household", {"members": [], "region": {year: unit["region"]}}
            )
            household["members"].extend(members)
        else:
            households[f"household_{index}"] = {
                "members": members,
                "region": {year: unit["region"]},
            }
    if tax_benefit_system is None:
        tax_benefit_system = without_wtc_reservation(system) if previous else system
    return Simulation(
        tax_benefit_system=tax_benefit_system,
        situation={"people": people, "benunits": benunits, "households": households},
    )


OUTPUTS = {
    "childcare": CHILDCARE,
    "reserve": "housing_benefit_wtc_disregard",
    "earnings_disregard": "housing_benefit_applicable_income_disregard",
    "limit": LIMIT,
    "income": "housing_benefit_applicable_income",
}


def results(sim, year):
    return {
        key: np.asarray(sim.calculate(variable, year), dtype=float)
        for key, variable in OUTPUTS.items()
    }


def assert_matches(actual, expected):
    """Compare each output with the scalar calculation, skipping a limit the
    law does not set."""
    for key, values in actual.items():
        wanted = [unit[key] for unit in expected]
        known = np.array([value is not None for value in wanted])
        np.testing.assert_allclose(
            values[known],
            np.array([value for value in wanted if value is not None], dtype=float),
            rtol=0,
            atol=TOLERANCE,
        )


def calculate(units, year, previous=False):
    return results(simulation(units, year, previous), year)


def same_supply(units, amount):
    """Supply ``amount`` as the population supplies its deduction or limit."""
    return {
        key: None if units[0][key] is None else amount
        for key in ("supplied", "supplied_limit")
    }


def assert_one_additional_disregard(units, actual):
    """The additional earnings disregard and a positive WTC disregard never
    both apply to a benefit unit."""
    standard = np.array([min(unit["net"], unit["standard"]) for unit in units])
    net = np.array([unit["net"] for unit in units])
    accommodation = np.minimum(
        [unit["accommodation"] for unit in units], net - standard
    )
    additional = actual["earnings_disregard"] - standard - accommodation
    # The WTC disregard is exactly nil where it does not apply.
    both = (additional > TOLERANCE) & (actual["reserve"] > 0)
    assert not both.any(), [unit for unit, b in zip(units, both) if b]


def test_issue_2730_reserves_wtc_before_childcare():
    sim = simulation([case()], 2024)
    # Calculate an existing variable first: main reproduces a numeric
    # failure (4,000 instead of 3,900), without needing the new variable.
    assert sim.calculate(CHILDCARE, 2024)[0] == pytest.approx(3_900, abs=TOLERANCE)
    assert sim.calculate("housing_benefit_wtc_disregard", 2024)[0] == 100
    assert sim.calculate("housing_benefit_applicable_income", 2024)[0] == 0


def test_lone_parent_uses_the_existing_earnings_and_work_conditions():
    sim = simulation([case()], 2024)
    # Let the existing rules assess the earnings, ordinary disregard and
    # work condition rather than supplying those intermediate assessments.
    for variable in (
        "housing_benefit_net_earnings",
        "housing_benefit_special_earnings_disregard",
        "meets_housing_benefit_additional_earnings_disregard_conditions",
    ):
        sim.delete_arrays(variable, 2024)
    sim.set_input("weekly_hours", 2024, [16, 0])
    assert sim.calculate("housing_benefit_wtc_disregard", 2024)[0] == 100
    assert sim.calculate(CHILDCARE, 2024)[0] == 3_900
    assert sim.calculate("housing_benefit_applicable_income", 2024)[0] == 0


@pytest.mark.parametrize("region", ["LONDON", "NORTHERN_IRELAND"])
def test_savings_credit_only_uses_the_corrected_childcare_modification(region):
    sim = simulation([case(pension_age=True, region=region)], 2024)
    for variable, value in {
        "in_receipt_of_savings_credit_only": True,
        "pension_credit_income": 10_000,
        "pension_credit": 500,
        "pension_credit_earnings_disregard": 1_040,
        "pension_credit_war_pension_income": 0,
    }.items():
        sim.set_input(variable, 2024, [value])
    # SI 2006/214 reg 27(4)(b), (5), reg 33(9); NI SR 2006/406 reg
    # 25(4)(b), (5), reg 31(9): correct the childcare modification using
    # the remaining WTC pool. The listed modifications do not deduct the
    # WTC reserve directly from the Secretary of State's assessment.
    # 10,000 + 500 - 3,900 - (1,300 - 1,040) = 6,340.
    assert sim.calculate("housing_benefit_wtc_disregard", 2024)[0] == 100
    assert sim.calculate(CHILDCARE, 2024)[0] == 3_900
    assert sim.calculate("housing_benefit_applicable_income", 2024)[0] == 6_340


@PROPERTY_SETTINGS
@given(units=POPULATIONS, year=st.sampled_from(YEARS))
@example(units=EDGE_CASES, year=2024)
@example(units=EDGE_CASES, year=2020)
@example(units=EDGE_CASES, year=2025)
@example(units=SUPPLIED_EDGE_CASES, year=2024)
@example(units=SUPPLIED_LIMIT_EDGE_CASES, year=2024)
def test_assessed_income_equals_and_never_falls_below_the_regulations(units, year):
    actual = calculate(units, year)
    expected = [legal_components(unit, year) for unit in units]
    assert_matches(actual, expected)
    assert np.all(
        actual["income"] + TOLERANCE >= np.array([unit["income"] for unit in expected])
    )


@PROPERTY_SETTINGS
@given(units=POPULATIONS, year=st.sampled_from(YEARS))
@example(units=EDGE_CASES, year=2024)
@example(units=SUPPLIED_EDGE_CASES, year=2020)
def test_wtc_disregard_is_bounded_and_does_not_stack_with_earnings(units, year):
    actual = calculate(units, year)
    annual_amount = 1_929.20 if year == 2020 else 889.20
    assert np.all(actual["reserve"] >= 0)
    assert np.all(
        actual["reserve"]
        <= np.minimum([unit["wtc"] for unit in units], annual_amount) + TOLERANCE
    )
    assert_one_additional_disregard(units, actual)


@PROPERTY_SETTINGS
@given(units=SUPPLIED_POPULATIONS, year=st.sampled_from(YEARS))
@example(units=[case(supplied=0)], year=2024)
# Earnings of 1,149.20 cover the 260 standard disregard, the supplied nil
# deduction and the 889.20 additional amount exactly, but not a 1p charge.
@example(
    units=[
        case(net=1_149.20, standard=260, childcare=1, children=1, wtc=0.01, supplied=0)
    ],
    year=2024,
)
@example(units=SUPPLIED_EDGE_CASES, year=2024)
@example(units=SUPPLIED_LIMIT_EDGE_CASES, year=2024)
def test_additional_earnings_and_wtc_disregards_never_both_apply(units, year):
    """Earnings, WTC, the standard and accommodation disregards and a
    supplied childcare deduction or limit never give a benefit unit both
    additional disregards."""
    assert_one_additional_disregard(units, calculate(units, year))


@PROPERTY_SETTINGS
@given(units=POPULATIONS, year=st.sampled_from(YEARS))
@example(units=EDGE_CASES, year=2024)
@example(units=EDGE_CASES, year=2025)
@example(units=SUPPLIED_EDGE_CASES, year=2024)
def test_previous_path_agrees_where_paragraph_56_does_not_apply(units, year):
    unchanged = [unit for unit in units if legal_components(unit, year)["reserve"] == 0]
    # Always include a work-condition failure, no WTC, and sufficient
    # earnings, so every population exercises the differential check.
    unchanged.extend(
        [
            case(worker=False, **same_supply(units, 0)),
            case(wtc=0, **same_supply(units, 3_000)),
            case(net=20_000, childcare=1_000, **same_supply(units, 1_000)),
        ]
    )
    actual = calculate(unchanged, year)
    previous = calculate(unchanged, year, previous=True)
    for variable in actual:
        if variable == "limit" and units[0]["supplied"] is not None:
            # A supplied deduction reads no limit. The limit still keeps back
            # the WTC para 56 would disregard with the whole capped charge,
            # where the previous path keeps back none.
            continue
        np.testing.assert_allclose(
            actual[variable], previous[variable], rtol=0, atol=TOLERANCE
        )


@PROPERTY_SETTINGS
@given(units=st.lists(families(), min_size=1, max_size=12), year=st.sampled_from(YEARS))
@example(units=EDGE_CASES, year=2024)
@example(units=EDGE_CASES, year=2020)
def test_supplying_the_calculated_deduction_changes_nothing(units, year):
    """A deduction a dataset or set_input supplies takes the calculated
    one's place in both para 17 tests and in income, so supplying the
    deduction the model calculates must leave every result unchanged."""
    calculated = calculate(units, year)
    supplied = [
        {**unit, "supplied": float(value)}
        for unit, value in zip(units, calculated["childcare"])
    ]
    replayed = calculate(supplied, year)
    for variable in calculated:
        np.testing.assert_allclose(
            replayed[variable], calculated[variable], rtol=0, atol=TOLERANCE
        )


@PROPERTY_SETTINGS
@given(units=st.lists(families(), min_size=1, max_size=12), year=st.sampled_from(YEARS))
@example(units=EDGE_CASES, year=2024)
@example(units=EDGE_CASES, year=2020)
@example(units=WITNESSES, year=2024)
def test_limit_keeps_back_the_wtc_disregard_in_force(units, year):
    """The limit tests Sch 4 para 17 with the whole capped charge, and the
    WTC disregard tests it with the deduction in force. Where the model
    calculates the deduction, the two agree: the limit keeps back exactly
    the WTC that the disregard takes."""
    actual = calculate(units, year)
    net = np.array([unit["net"] for unit in units])
    standard = np.minimum(net, [unit["standard"] for unit in units])
    accommodation = np.minimum(
        [unit["accommodation"] for unit in units], net - standard
    )
    wtc = np.array([unit["wtc"] for unit in units])
    ctc = np.array([unit["ctc"] for unit in units])
    np.testing.assert_allclose(
        actual["limit"],
        np.maximum(net - standard - accommodation, 0)
        + np.maximum(wtc - actual["reserve"], 0)
        + np.maximum(ctc, 0),
        rtol=0,
        atol=TOLERANCE,
    )


@pytest.mark.parametrize("offset", [-0.01, 0, 0.01])
def test_additional_earnings_threshold_includes_equality(offset):
    unit = case(net=6_349.20 + offset)
    actual = calculate([unit], 2024)
    assert actual["reserve"][0] == (100 if offset < 0 else 0)
    assert actual["earnings_disregard"][0] == pytest.approx(
        1_300 if offset < 0 else 2_189.20, abs=TOLERANCE
    )


@pytest.mark.parametrize("offset", [-0.01, 0, 0.01])
def test_threshold_compares_pence_where_float32_rounds_down(offset):
    """Float32 stores £1,149.20 as £1,149.19995. Sch 4 para 17(1) compares
    pence, so earnings of £1,149.20 still cover the £260 standard disregard
    and the £889.20 additional amount, and para 56 does not apply."""
    unit = case(net=1_149.20 + offset, standard=260, childcare=0, children=0)
    actual = calculate([unit], 2024)
    assert actual["reserve"][0] == (100 if offset < 0 else 0)
    assert actual["earnings_disregard"][0] == pytest.approx(
        260 if offset < 0 else 1_149.20, abs=TOLERANCE
    )


@pytest.mark.parametrize("year", YEARS)
def test_wtc_disregard_honours_the_historical_amount_and_cessation(year):
    unit = case(net=500, standard=260, childcare=0, children=0, wtc=2_000)
    actual = calculate([unit], year)
    expected = 0 if year >= 2025 else 1_929.20 if year == 2020 else 889.20
    assert actual["reserve"][0] == pytest.approx(expected, abs=TOLERANCE)
    assert actual["income"][0] == pytest.approx(2_240 - expected, abs=TOLERANCE)


def test_negative_wtc_gives_no_disregard():
    actual = calculate([case(net=500, standard=260, childcare=0, wtc=-100)], 2024)
    assert actual["reserve"][0] == 0


@pytest.mark.parametrize(
    "accommodation,reserve,earnings_disregard",
    [
        # Sch 4 para 17(3)(a): 2,000 >= 260 + 889.20, so para 17(1) applies.
        (0, 0, 260 + 889.20),
        # 2,000 < 260 + 1,000 + 889.20, so para 56 reserves 889.20 of WTC.
        (1_000, 889.20, 260 + 1_000),
    ],
)
def test_accommodation_disregard_counts_in_the_additional_earnings_test(
    accommodation, reserve, earnings_disregard
):
    unit = case(
        net=2_000,
        standard=260,
        accommodation=accommodation,
        childcare=0,
        children=0,
        wtc=1_000,
    )
    actual = calculate([unit], 2024)
    assert actual["reserve"][0] == pytest.approx(reserve, abs=TOLERANCE)
    assert actual["earnings_disregard"][0] == pytest.approx(
        earnings_disregard, abs=TOLERANCE
    )


def test_supplied_childcare_deduction_keeps_one_additional_disregard():
    sim = simulation([case()], 2024)
    sim.set_input(CHILDCARE, 2024, [0])
    actual = results(sim, 2024)
    # Sch 4 para 17: 5,200 >= 1,300 + 0 + 889.20, so para 56 does not apply.
    assert actual["earnings_disregard"][0] == pytest.approx(2_189.20, abs=TOLERANCE)
    assert actual["reserve"][0] == 0
    # 5,200 + 100 - 2,189.20 - 0, as without the WTC disregard.
    assert actual["income"][0] == pytest.approx(3_110.80, abs=TOLERANCE)


def test_supplied_limit_above_the_charge_leaves_the_capped_charge():
    sim = simulation([case(net=8_000)], 2024)
    sim.set_input(LIMIT, 2024, [10_000])
    actual = results(sim, 2024)
    # Reg 27(1)(c), (3): the deduction stops at the 4,160 charge, and
    # 8,000 >= 1,300 + 4,160 + 889.20, so para 17(1) applies and para 56
    # does not: 8,000 + 100 - 2,189.20 - 4,160.
    assert actual["childcare"][0] == pytest.approx(4_160, abs=TOLERANCE)
    assert actual["earnings_disregard"][0] == pytest.approx(2_189.20, abs=TOLERANCE)
    assert actual["reserve"][0] == 0
    assert actual["income"][0] == pytest.approx(1_750.80, abs=TOLERANCE)


def test_supplied_childcare_limit_keeps_one_additional_disregard():
    sim = simulation([case()], 2024)
    sim.set_input(LIMIT, 2024, [0])
    actual = results(sim, 2024)
    assert actual["childcare"][0] == 0
    assert actual["earnings_disregard"][0] == pytest.approx(2_189.20, abs=TOLERANCE)
    assert actual["reserve"][0] == 0
    assert actual["income"][0] == pytest.approx(3_110.80, abs=TOLERANCE)


@pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
def test_dataset_supplied_childcare_deduction_keeps_one_additional_disregard():
    person = pd.DataFrame(
        {
            "person_id": [1, 2],
            "person_benunit_id": [1, 1],
            "person_household_id": [1, 1],
            "age": [40, 8],
            "childcare_expenses": [4_160.0, 0.0],
        }
    )
    benunit = pd.DataFrame(
        {
            "benunit_id": [1],
            "housing_benefit_net_earnings": [5_200.0],
            "housing_benefit_special_earnings_disregard": [1_300.0],
            "housing_benefit_permitted_work_disregard": [0.0],
            "housing_benefit_specified_or_temporary_accommodation_disregard": [0.0],
            "housing_benefit_on_passporting_benefit": [False],
            "meets_housing_benefit_additional_earnings_disregard_conditions": [True],
            "num_relevant_children_for_housing_benefit_childcare": [1],
            "housing_benefit_childcare_work_condition": [True],
            "working_tax_credit": [100.0],
            "child_tax_credit": [0.0],
            CHILDCARE: [0.0],
        }
    )
    household = pd.DataFrame(
        {
            "household_id": [1],
            "region": ["LONDON"],
            "tenure_type": ["RENT_PRIVATELY"],
            "council_tax": [1_500.0],
            "rent": [0.0],
            "household_weight": [1.0],
        }
    )
    sim = UKSimulation(
        dataset=UKSingleYearDataset(
            person=person, benunit=benunit, household=household, fiscal_year=2024
        )
    )
    assert sim.calculate(CHILDCARE, 2024)[0] == 0
    assert sim.calculate(
        "housing_benefit_applicable_income_disregard", 2024
    ) == pytest.approx([2_189.20], abs=TOLERANCE)
    assert sim.calculate("housing_benefit_wtc_disregard", 2024)[0] == 0


class neutralized_childcare(Reform):
    def apply(self):
        self.neutralize_variable(CHILDCARE)


class half_capped_childcare(Variable):
    value_type = float
    entity = BenUnit
    definition_period = YEAR

    def formula(benunit, period, parameters):
        return hb_capped_childcare_charges(benunit, period, parameters) / 2


half_capped_childcare.__name__ = CHILDCARE


class halve_capped_childcare(Reform):
    def apply(self):
        self.update_variable(half_capped_childcare)


class input_childcare(Variable):
    value_type = float
    entity = BenUnit
    label = "Housing Benefit childcare deduction without a formula"
    definition_period = YEAR


input_childcare.__name__ = CHILDCARE


class childcare_without_formula(Reform):
    def apply(self):
        self.replace_variable(input_childcare)


@pytest.mark.parametrize(
    "reform,childcare,income",
    [
        # Nil deduction: 5,200 + 100 - (1,300 + 889.20).
        (neutralized_childcare, 0, 3_110.80),
        (childcare_without_formula, 0, 3_110.80),
        # 2,080 deduction: 5,200 >= 1,300 + 2,080 + 889.20, so para 17(1)
        # applies; 5,200 + 100 - 2,189.20 - 2,080.
        (halve_capped_childcare, 2_080, 1_030.80),
    ],
)
def test_reformed_childcare_deduction_keeps_one_additional_disregard(
    reform, childcare, income
):
    sim = simulation([case()], 2024, tax_benefit_system=reform(system))
    actual = results(sim, 2024)
    assert actual["childcare"][0] == pytest.approx(childcare, abs=TOLERANCE)
    assert actual["earnings_disregard"][0] == pytest.approx(2_189.20, abs=TOLERANCE)
    assert actual["reserve"][0] == 0
    assert actual["income"][0] == pytest.approx(income, abs=TOLERANCE)


class limit_reading_childcare(Variable):
    value_type = float
    entity = BenUnit
    definition_period = YEAR

    def formula(benunit, period, parameters):
        charges = hb_capped_childcare_charges(benunit, period, parameters) / 2
        return min_(charges, benunit(LIMIT, period))


limit_reading_childcare.__name__ = CHILDCARE


class limit_reading_reform(Reform):
    def apply(self):
        self.update_variable(limit_reading_childcare)


@pytest.mark.parametrize(
    "unit,expected",
    [
        # The limit keeps back the 100 of WTC, since 5,200 < 1,300 + 4,160 +
        # 889.20, and comes to 3,900; the deduction is min(2,080, 3,900).
        # 5,200 >= 1,300 + 2,080 + 889.20, so para 17(1) applies and para 56
        # does not: 5,200 + 100 - 2,189.20 - 2,080.
        (
            case(),
            dict(
                childcare=2_080,
                reserve=0,
                earnings_disregard=2_189.20,
                limit=3_900,
                income=1_030.80,
            ),
        ),
        # The limit binds. 2,000 < 260 + 9,100 + 889.20, so it keeps back
        # 889.20 of WTC: 1,740 of earnings and 110.80 of WTC, 1,850.80. The
        # deduction is min(4,550, 1,850.80), and 2,000 < 260 + 1,850.80 +
        # 889.20, so para 56 disregards 889.20. Income: 2,000 + 1,000 + 1,000
        # - 260 - 889.20 - 1,850.80.
        (
            case(net=2_000, standard=260, childcare=9_100, wtc=1_000, other=1_000),
            dict(
                childcare=1_850.80,
                reserve=889.20,
                earnings_disregard=260,
                limit=1_850.80,
                income=1_000,
            ),
        ),
    ],
)
def test_replacement_deduction_can_read_the_limit(unit, expected):
    """A replacement deduction that reads the earnings and tax-credit limit
    runs: the limit tests para 17 with the whole capped charge, so it reads
    neither the deduction nor the WTC disregard."""
    sim = simulation([unit], 2024, tax_benefit_system=limit_reading_reform(system))
    actual = results(sim, 2024)
    for key, value in expected.items():
        assert actual[key][0] == pytest.approx(value, abs=TOLERANCE), key


def test_neutralizing_the_wtc_disregard_restores_the_previous_path():
    """Childcare draws on all WTC again: 5,200 - 1,300 + 100 = 4,000 of the
    4,160 charge. 5,200 < 1,300 + 4,000 + 889.20, so the additional earnings
    disregard does not apply. Income: 5,200 + 100 + 1,000 - 1,300 - 4,000."""
    actual = calculate([case(other=1_000)], 2024, previous=True)
    assert actual["reserve"][0] == 0
    assert actual["limit"][0] == pytest.approx(4_000, abs=TOLERANCE)
    assert actual["childcare"][0] == pytest.approx(4_000, abs=TOLERANCE)
    assert actual["earnings_disregard"][0] == pytest.approx(1_300, abs=TOLERANCE)
    assert actual["income"][0] == pytest.approx(1_000, abs=TOLERANCE)


def test_supplied_wtc_disregard_reaches_the_limit():
    sim = simulation([case(other=1_000)], 2024)
    sim.set_input("housing_benefit_wtc_disregard", 2024, [50])
    actual = results(sim, 2024)
    # Childcare draws on 5,200 - 1,300 = 3,900 of earnings and the 100 - 50
    # = 50 of WTC the supplied disregard leaves: 3,950 of the 4,160 charge.
    # 5,200 < 1,300 + 3,950 + 889.20, so the additional earnings disregard
    # does not apply. Income: 5,200 + 100 + 1,000 - 1,300 - 50 - 3,950.
    assert actual["reserve"][0] == 50
    assert actual["limit"][0] == pytest.approx(3_950, abs=TOLERANCE)
    assert actual["childcare"][0] == pytest.approx(3_950, abs=TOLERANCE)
    assert actual["earnings_disregard"][0] == pytest.approx(1_300, abs=TOLERANCE)
    assert actual["income"][0] == pytest.approx(1_000, abs=TOLERANCE)


def test_supplied_deduction_keeps_its_value():
    """The childcare bounds cover the deduction the model calculates. A
    supplied £25,000 stays £25,000, above the £4,160 charge and the £3,900
    of earnings the standard disregard leaves; with it, income is nil."""
    actual = calculate([case(supplied=25_000)], 2024)
    assert actual["childcare"][0] == 25_000
    assert actual["reserve"][0] == 100
    assert actual["income"][0] == 0


def test_supplied_deduction_leaves_the_limit_on_the_whole_charge():
    """A supplied deduction reads no limit. The limit still tests para 17
    with the whole capped charge: 5,200 < 1,300 + 4,160 + 889.20, so it keeps
    back the 100 of WTC and comes to 3,900, though with the supplied nil
    deduction para 17(1) applies and para 56 disregards nothing."""
    sim = simulation([case()], 2024)
    sim.set_input(CHILDCARE, 2024, [0])
    actual = results(sim, 2024)
    assert actual["limit"][0] == pytest.approx(3_900, abs=TOLERANCE)
    assert actual["reserve"][0] == 0
    assert actual["earnings_disregard"][0] == pytest.approx(2_189.20, abs=TOLERANCE)


def assert_forwarding_changes_nothing(build, systems, outputs):
    """Each forwarding reform alone leaves every output as the model's.
    ``build`` makes the population's simulation under a system."""
    expected = outputs(build(systems[None]))
    for name, reformed in systems.items():
        if name is None:
            continue
        actual = outputs(build(reformed))
        for key, values in expected.items():
            np.testing.assert_allclose(
                actual[key], values, rtol=0, atol=TOLERANCE, err_msg=f"{name}: {key}"
            )


@PROPERTY_SETTINGS
@given(units=POPULATIONS)
@example(units=WITNESSES)
@example(units=EDGE_CASES)
@example(units=SUPPLIED_EDGE_CASES)
@example(units=SUPPLIED_LIMIT_EDGE_CASES)
def test_forwarding_reforms_change_nothing(units):
    """A reform that replaces the childcare deduction, its limit or the WTC
    disregard with a formula that only calls the model's own runs without a
    circular definition and changes no output, with and without WTC."""
    assert_forwarding_changes_nothing(
        lambda tax_benefit_system: simulation(
            units, 2024, tax_benefit_system=tax_benefit_system
        ),
        forwarded_systems(),
        lambda sim: results(sim, 2024),
    )


@pytest.mark.parametrize("name", FORWARDED_VARIABLES)
def test_forwarding_reform_runs_for_an_adult_without_income(name):
    """One adult aged 40, with no income, children, childcare or WTC, and
    every other value left to the model."""
    situation = {
        "people": {"adult": {"age": {2024: 40}}},
        "benunits": {"family": {"members": ["adult"]}},
        "households": {"home": {"members": ["adult"]}},
    }
    baseline = Simulation(tax_benefit_system=system, situation=situation)
    reformed = Simulation(tax_benefit_system=forwarded(name), situation=situation)
    for variable in (*OUTPUTS.values(), "housing_benefit_entitlement"):
        assert (
            reformed.calculate(variable, 2024)[0]
            == baseline.calculate(variable, 2024)[0]
        ), variable
    assert baseline.calculate(CHILDCARE, 2024)[0] == 0


# The issue's family with and without the work condition and WTC, a family
# whose limit binds, one whose earnings fund the additional disregard, a
# pension-age claimant and a Northern Ireland family.
REPLACEMENT_UNITS = [
    *WITNESSES,
    case(net=2_000, standard=260, childcare=9_100, wtc=1_000, other=1_000),
    case(net=10_000),
    case(pension_age=True),
    case(region="NORTHERN_IRELAND"),
]


def replacement_outputs(tax_benefit_system, year):
    """Every output, award included, for ``REPLACEMENT_UNITS``, with the model
    dating the accommodation disregard."""
    sim = simulation(
        REPLACEMENT_UNITS,
        year,
        tax_benefit_system=tax_benefit_system,
        dated_accommodation=True,
    )
    award = sim.calculate("housing_benefit_entitlement", year)
    return {**results(sim, year), "award": np.asarray(award, dtype=float)}


@cache
def model_replacement_outputs(year):
    """The model's outputs for ``REPLACEMENT_UNITS``, with tax credits kept in
    2026-27."""
    return replacement_outputs(system if year == 2024 else tax_credits_kept(), year)


@pytest.mark.parametrize("year", [2024, 2026])
@pytest.mark.parametrize("mode", COMPUTED_REPLACEMENTS)
def test_computed_replacements_of_the_wtc_disregard_change_nothing(mode, year):
    """A reform that replaces the WTC disregard with a variable core computes
    from the model's own, through a formula or through adds or subtracts,
    each listing it or naming a parameter that lists it, runs without a
    circular definition and changes no output, award included. In 2026-27
    tax credits stay in payment, and the model dates the accommodation
    disregard for families outside specified or temporary accommodation."""
    reformed = computed_replacement(
        mode, system if year == 2024 else tax_credits_kept()
    )
    # Core computes adds and subtracts only where no formula runs.
    assert (reformed.get_variable(WTC_DISREGARD).get_formula(year) is None) == (
        mode != "formula"
    )
    expected = model_replacement_outputs(year)
    actual = replacement_outputs(reformed, year)
    for key, values in expected.items():
        np.testing.assert_allclose(
            actual[key], values, rtol=0, atol=TOLERANCE, err_msg=f"{mode}: {key}"
        )
    # Para 56 applies to the issue's family, and to the family whose limit
    # binds: the lesser of 1,000 of WTC and 889.20.
    np.testing.assert_allclose(
        expected["reserve"][3:5], [100, 889.20], rtol=0, atol=TOLERANCE
    )


@pytest.mark.parametrize(
    "masked,limit,income",
    [
        # Core uprates the 2023 input of 50 to 60 and reads no other
        # variable, so the limit keeps back 60: 3,900 of earnings and 40 of
        # WTC, 3,940. 5,200 < 1,300 + 3,940 + 889.20, so the additional
        # earnings disregard does not apply. Income: 5,200 + 100 + 1,000 -
        # 1,300 - 60 - 3,940.
        (False, 3_940, 1_000),
        # Core calculates the mask, and so the deduction, before it uprates
        # the input. The limit tests para 17 with the whole capped charge
        # instead: 5,200 < 1,300 + 4,160 + 889.20, so it keeps back the 100
        # of WTC and comes to 3,900. The deduction is positive, so the WTC
        # disregard is the uprated 60. Income: 5,200 + 100 + 1,000 - 1,300 -
        # 60 - 3,900.
        (True, 3_900, 1_040),
    ],
)
def test_input_replacement_reaches_the_limit_unless_reading_it_reads_more(
    masked, limit, income
):
    """A reform that leaves the WTC disregard as an input reaches the limit,
    including an amount core uprates from an earlier year's input. One with
    a defined_for mask does not."""
    sim = simulation(
        [case(other=1_000)], 2024, tax_benefit_system=input_replacement(masked)
    )
    sim.set_input(WTC_DISREGARD, 2023, [50])
    actual = results(sim, 2024)
    assert actual["reserve"][0] == pytest.approx(60, abs=TOLERANCE)
    assert actual["limit"][0] == pytest.approx(limit, abs=TOLERANCE)
    assert actual["childcare"][0] == pytest.approx(limit, abs=TOLERANCE)
    assert actual["earnings_disregard"][0] == pytest.approx(1_300, abs=TOLERANCE)
    assert actual["income"][0] == pytest.approx(income, abs=TOLERANCE)


def test_revived_tax_credits_with_the_accommodation_disregard():
    """Under a reform that keeps tax credits, the 2027 accommodation
    disregard (£77.73 a week from 5 October 2026) can leave earnings short
    of the additional amount, and para 56 then reserves WTC."""
    year = 2027
    unit = case(net=2_000, standard=260, childcare=0, children=0, wtc=1_000)
    people = {
        "adult": {
            "age": {year: 40},
            "is_claimant_or_partner": {year: True},
            "employment_income": {year: unit["net"]},
        }
    }
    family = {
        "members": ["adult"],
        "in_specified_or_temporary_accommodation": {year: True},
        "housing_benefit_net_earnings": {year: unit["net"]},
        "housing_benefit_special_earnings_disregard": {year: unit["standard"]},
        "housing_benefit_permitted_work_disregard": {year: 0},
        "housing_benefit_on_passporting_benefit": {year: False},
        "housing_benefit_pension_age_regulations_apply": {year: False},
        "meets_housing_benefit_additional_earnings_disregard_conditions": {year: True},
        "working_tax_credit": {year: unit["wtc"]},
        "child_tax_credit": {year: 0},
    }
    sim = UKSimulation(
        situation={
            "people": people,
            "benunits": {"family": family},
            "households": {"home": {"members": ["adult"]}},
        },
        reform={"gov.dwp.tax_credits.active": {"2027": True}},
    )
    accommodation = sim.calculate(
        "housing_benefit_specified_or_temporary_accommodation_disregard", year
    )[0]
    assert accommodation == pytest.approx(77.73 * 52, abs=TOLERANCE)
    # 2,000 < 260 + min(4,041.96, 1,740) + 889.20: para 56 reserves 889.20.
    assert sim.calculate("housing_benefit_wtc_disregard", year)[0] == pytest.approx(
        889.20, abs=TOLERANCE
    )
    assert sim.calculate(
        "housing_benefit_applicable_income_disregard", year
    ) == pytest.approx([2_000], abs=TOLERANCE)
