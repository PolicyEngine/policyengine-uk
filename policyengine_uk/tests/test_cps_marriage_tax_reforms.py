import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.reforms.cps.marriage_tax_reforms import (
    create_expanded_ma_reform,
    create_marriage_neutral_income_tax_reform,
)

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

YEARS = (2025, 2026)
CPS = "gov.contrib.cps.marriage_tax_reforms"
SPAN = "2025-01-01.2026-12-31"
EXPANDED = {
    "expanded_ma.ma_rate": 1,
    "expanded_ma.remove_income_condition": True,
    "expanded_ma.max_child_age": 5,
}
NEUTRAL = {
    "marriage_neutral_it.neutralise_income_tax": True,
    "marriage_neutral_it.max_child_age": 5,
}


def couple(
    year, first, second=0, *, child_age=4, married=True, region="LONDON", freeze=True
):
    def inputs(values):
        if isinstance(values, (int, float)):
            values = {"employment_income": values}
        return {name: {year: value} for name, value in {"age": 40, **values}.items()}

    people = {"first": inputs(first), "second": inputs(second)}
    if child_age is not None:
        people["child"] = {"age": {year: child_age}}
    members = list(people)
    household = {"members": members, "region": {year: region}}
    benunit = {"members": members, "is_married": {year: married}}
    if freeze:
        household["household_benefits"] = {year: 0}
        benunit["child_benefit"] = {year: 0}
    return {
        "people": people,
        "benunits": {"couple": benunit},
        "households": {"home": household},
    }


def changes(settings):
    return {f"{CPS}.{name}": {SPAN: value} for name, value in settings.items()}


@pytest.mark.parametrize("year", YEARS)
def test_full_transfer_deducts_unused_allowance_from_taxable_income(year):
    situation = couple(year, 60_000)
    baseline = Simulation(situation=situation)
    reformed = Simulation(situation=situation, reform=changes(EXPANDED))

    assert reformed.calculate("marriage_allowance", year) == pytest.approx(
        [12_570, 0, 0]
    )
    assert reformed.calculate("marriage_allowance_tax_reduction", year).tolist() == [
        0,
        0,
        0,
    ]
    assert reformed.calculate("allowances", year) == pytest.approx([25_140, 0, 12_570])
    assert reformed.calculate("income_tax", year) == pytest.approx([6_972, 0, 0])
    assert reformed.calculate("household_net_income", year) - baseline.calculate(
        "household_net_income", year
    ) == pytest.approx([4_460], abs=0.01)


@pytest.mark.parametrize("year", YEARS)
@pytest.mark.parametrize(
    "first,second,transfer,tax",
    [(30_000, 12_569.50, 0.50, 3_485.90), (125_140, 0, 12_570, 37_488)],
)
def test_full_transfer_preserves_the_unused_amount_after_taper(
    year, first, second, transfer, tax
):
    reformed = Simulation(
        situation=couple(year, first, second), reform=changes(EXPANDED)
    )
    assert reformed.calculate("marriage_allowance", year) == pytest.approx(
        [transfer, 0, 0]
    )
    assert reformed.calculate("income_tax", year) == pytest.approx(
        [tax, 0, 0], abs=0.01
    )


@pytest.mark.parametrize("year", YEARS)
def test_two_spouses_who_need_no_allowance_keep_their_own_allowances(year):
    reformed = Simulation(situation=couple(year, 0, 0), reform=changes(EXPANDED))
    assert np.all(reformed.calculate("marriage_allowance", year) == 0)
    assert np.all(reformed.calculate("income_tax", year) == 0)


@pytest.mark.parametrize("year", YEARS)
def test_neutral_tax_preserves_trade_loss_relief_outside_the_age_limit(year):
    situation = couple(
        year, {"employment_income": 30_000, "trading_loss": 10_000}, child_age=None
    )
    baseline = Simulation(situation=situation)
    reformed = Simulation(situation=situation, reform=changes(NEUTRAL))
    for output in (
        "net_income",
        "marriage_allowance",
        "income_tax",
        "household_net_income",
    ):
        np.testing.assert_array_equal(
            reformed.calculate(output, year), baseline.calculate(output, year)
        )
    assert reformed.calculate("net_income", year).tolist() == [20_000, 0]
    assert reformed.calculate("income_tax", year).tolist() == [1_234, 0]


@pytest.mark.parametrize("year", YEARS)
def test_neutral_tax_pools_income_after_trade_loss_relief(year):
    situation = couple(
        year, {"employment_income": 60_000, "trading_loss": 10_000}, 20_000
    )
    reformed = Simulation(situation=situation, reform=changes(NEUTRAL))
    assert reformed.calculate("net_income", year).tolist() == [35_000, 35_000, 0]
    assert reformed.calculate("income_tax", year).tolist() == [4_486, 4_486, 0]


@pytest.mark.parametrize("year", YEARS)
def test_expanded_allowance_preserves_the_cohabitants_income_conditions(year):
    situation = couple(year, 60_000, married=False)
    baseline = Simulation(situation=situation)
    reformed = Simulation(situation=situation, reform=changes(EXPANDED))
    assert reformed.calculate("meets_expanded_ma_conditions", year).tolist() == [
        False,
        False,
        False,
    ]
    np.testing.assert_array_equal(
        reformed.calculate("meets_marriage_allowance_income_conditions", year),
        baseline.calculate("meets_marriage_allowance_income_conditions", year),
    )


@pytest.mark.parametrize("year", YEARS)
@pytest.mark.parametrize(
    "factory,qualified,income",
    [
        (create_expanded_ma_reform, "meets_expanded_ma_conditions", [60_000, 0, 0]),
        (
            create_marriage_neutral_income_tax_reform,
            "meets_ma_neutral_tax_conditions",
            [30_000, 30_000, 0],
        ),
    ],
)
def test_the_optional_education_filter_uses_the_childs_current_enrolment(
    year, factory, qualified, income
):
    situation = couple(year, 60_000, child_age=17)
    student = situation["people"]["child"]
    student["highest_education"] = {year: "LOWER_SECONDARY"}
    student["current_education"] = {year: "UPPER_SECONDARY"}
    reform = factory(child_education_levels=["UPPER_SECONDARY"])
    reformed = Simulation(situation=situation, reform=reform)
    assert reformed.calculate(qualified, year).tolist() == [True, True, False]
    assert reformed.calculate("net_income", year).tolist() == income
    student["current_education"] = {year: "NOT_IN_EDUCATION"}
    reformed = Simulation(situation=situation, reform=reform)
    assert reformed.calculate(qualified, year).tolist() == [False, False, False]
    assert reformed.calculate("net_income", year).tolist() == [60_000, 0, 0]
