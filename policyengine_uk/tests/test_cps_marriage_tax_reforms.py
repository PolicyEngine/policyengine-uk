import numpy as np
import pytest
from policyengine_core import periods

from policyengine_uk import Simulation
from policyengine_uk.reforms.cps.marriage_tax_reforms import (
    create_expanded_ma_reform,
    create_marriage_tax_reform,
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


@pytest.mark.parametrize("year", YEARS)
@pytest.mark.parametrize(
    "income,individual_tax",
    [
        ("savings_interest_income", (2_286, 2_286)),
        ("dividend_income", (1_481.375, 1_819.975)),
        ("property_income", (3_486, 3_486)),
    ],
)
def test_the_split_preserves_the_income_category(year, income, individual_tax):
    first = {income: 60_000}
    if income == "property_income":
        first["property_finance_costs"] = 10_000
    simulation = Simulation(situation=couple(year, first), reform=changes(NEUTRAL))
    tax = individual_tax[year - 2025]
    assert simulation.calculate("net_income", year).tolist() == [30_000, 30_000, 0]
    if income == "property_income":
        assert simulation.calculate(
            "taxable_property_income_after_allowances", year
        ) == pytest.approx([17_430, 17_430, 0])
        assert simulation.calculate(
            "property_finance_costs_relieved", year
        ).tolist() == [10_000, 0, 0]
        assert simulation.calculate("income_tax", year) == pytest.approx(
            [tax - 2_000, tax, 0], abs=0.01
        )
    else:
        assert simulation.calculate("earned_taxable_income", year).tolist() == [0, 0, 0]
        assert simulation.calculate("income_tax", year) == pytest.approx(
            [tax, tax, 0], abs=0.01
        )


@pytest.mark.parametrize("year", YEARS)
def test_the_split_keeps_trade_loss_relief_in_the_savings_tax_base(year):
    situation = couple(
        year, {"savings_interest_income": 70_000, "trading_loss": 20_000}
    )
    simulation = Simulation(situation=situation, reform=changes(NEUTRAL))
    assert simulation.calculate(
        "trade_loss_relief_against_general_income", year
    ).tolist() == [20_000, 0, 0]
    assert simulation.calculate("net_income", year).tolist() == [25_000, 25_000, 0]
    assert simulation.calculate("income_tax", year) == pytest.approx([1_286, 1_286, 0])


@pytest.mark.parametrize("year", YEARS)
def test_spouses_keep_separate_income_when_gift_aid_makes_it_cheaper(year):
    situation = couple(year, {"employment_income": 80_000, "gift_aid": 24_000}, 30_000)
    simulation = Simulation(situation=situation, reform=changes(NEUTRAL))
    assert simulation.calculate("cps_elects_to_split_income", year).tolist() == [
        False,
        False,
        False,
    ]
    assert simulation.calculate("net_income", year).tolist() == [80_000, 30_000, 0]
    assert simulation.calculate("income_tax", year).tolist() == [13_486, 3_486, 0]

    simulation.set_input("gift_aid", year, [0, 0, 0])
    assert simulation.calculate("cps_elects_to_split_income", year).tolist() == [
        True,
        True,
        False,
    ]
    assert simulation.calculate("net_income", year).tolist() == [55_000, 55_000, 0]
    assert simulation.calculate("income_tax", year).tolist() == [9_432, 9_432, 0]


def households(*situations):
    merged = {"people": {}, "benunits": {}, "households": {}}
    for index, situation in enumerate(situations):
        for entity, group in situation.items():
            for name, values in group.items():
                fields = values.copy()
                if "members" in fields:
                    fields["members"] = [
                        f"{member}_{index}" for member in fields["members"]
                    ]
                merged[entity][f"{name}_{index}"] = fields
    return merged


@pytest.mark.parametrize("year", YEARS)
@pytest.mark.parametrize("cap", (5, 12, 19))
def test_only_married_spouses_with_children_under_the_age_limit_gain(year, cap):
    cases = (
        (cap - 1, True),
        (cap, True),
        (cap + 1, True),
        (None, True),
        (cap - 1, False),
    )
    situation = households(
        *(
            couple(year, 60_000, child_age=age, married=married)
            for age, married in cases
        ),
        couple(year, 30_000, 30_000, child_age=cap - 1),
    )
    baseline = Simulation(situation=situation)
    expanded = Simulation(
        situation=situation,
        reform=changes({**EXPANDED, "expanded_ma.max_child_age": cap}),
    )
    neutral = Simulation(
        situation=situation,
        reform=changes({**NEUTRAL, "marriage_neutral_it.max_child_age": cap}),
    )
    for simulation, allowance, individual_tax, net_income in (
        (expanded, [12_570, 0, 0], [6_972, 0, 0], [60_000, 0, 0]),
        (neutral, [0, 0, 0], [3_486, 3_486, 0], [30_000, 30_000, 0]),
    ):
        for output, eligible_values in (
            ("marriage_allowance", allowance),
            ("income_tax", individual_tax),
            ("net_income", net_income),
        ):
            actual = simulation.calculate(output, year)
            assert actual[:3] == pytest.approx(eligible_values)
            np.testing.assert_array_equal(
                actual[3:], baseline.calculate(output, year)[3:]
            )
        net_delta = simulation.calculate(
            "household_net_income", year
        ) - baseline.calculate("household_net_income", year)
        assert net_delta == pytest.approx([4_460, 0, 0, 0, 0, 0], abs=0.01)


@pytest.mark.parametrize("year", YEARS)
def test_default_parameters_and_a_forced_inactive_gate_match_baseline(year):
    situations = tuple(
        couple(year, first, second, child_age=child)
        for first, second, child in (
            (60_000, 0, 4),
            (30_000, 12_569.50, None),
            ({"employment_income": 30_000, "dividend_income": 3_000}, 0, None),
        )
    )
    situation = households(*situations)
    baseline = Simulation(situation=situation)
    defaults = Simulation(
        situation=situation,
        reform=changes(
            {
                "expanded_ma.ma_rate": 0.1,
                "expanded_ma.remove_income_condition": False,
                "expanded_ma.max_child_age": 0,
                "marriage_neutral_it.neutralise_income_tax": False,
                "marriage_neutral_it.max_child_age": 0,
            }
        ),
    )
    assert (
        create_marriage_tax_reform(
            defaults.tax_benefit_system.parameters, periods.period(year)
        )
        is None
    )
    inactive_reforms = (
        create_expanded_ma_reform(max_child_age=0),
        create_marriage_neutral_income_tax_reform(max_child_age=0),
    )
    for simulation in (
        defaults,
        *(
            Simulation(situation=situation, reform=reform)
            for reform in inactive_reforms
        ),
    ):
        for output in (
            "net_income",
            "adjusted_net_income",
            "allowances",
            "received_allowances_savings_income",
            "received_allowances_dividend_income",
            "meets_marriage_allowance_income_conditions",
            "marriage_allowance",
            "marriage_allowance_reduction_at_stake",
            "marriage_allowance_tax_reduction",
            "income_tax",
            "household_net_income",
        ):
            np.testing.assert_array_equal(
                simulation.calculate(output, year), baseline.calculate(output, year)
            )


@pytest.mark.parametrize("year", YEARS)
def test_zero_parameter_age_limits_allow_childless_spouses(year):
    situation = couple(year, 60_000, child_age=None)
    for settings, cap, income in (
        (EXPANDED, "expanded_ma.max_child_age", [6_972, 0]),
        (NEUTRAL, "marriage_neutral_it.max_child_age", [3_486, 3_486]),
    ):
        simulation = Simulation(
            situation=situation, reform=changes({**settings, cap: 0})
        )
        assert simulation.calculate("income_tax", year).tolist() == income


@pytest.mark.parametrize("year", YEARS)
def test_the_factory_tuple_compares_tax_with_the_expanded_allowance_in_place(year):
    situation = households(*(couple(year, 60_000, child_age=age) for age in (4, 5, 12)))
    simulation = Simulation(situation=situation)
    simulation.apply_reform(
        changes({**EXPANDED, **NEUTRAL, "expanded_ma.max_child_age": 12})
    )
    reform = create_marriage_tax_reform(
        simulation.tax_benefit_system.parameters, periods.period(year)
    )
    assert isinstance(reform, tuple) and len(reform) == 2
    simulation.apply_reform(reform)
    assert simulation.calculate("net_income", year).tolist() == [
        30_000,
        30_000,
        0,
        60_000,
        0,
        0,
        60_000,
        0,
        0,
    ]
    assert simulation.calculate("marriage_allowance", year).tolist() == [
        0,
        0,
        0,
        12_570,
        0,
        0,
        0,
        0,
        0,
    ]
    assert simulation.calculate("income_tax", year).tolist() == [
        3_486,
        3_486,
        0,
        6_972,
        0,
        0,
        11_432,
        0,
        0,
    ]


@pytest.mark.parametrize("year", YEARS)
def test_each_reform_applies_the_households_income_tax_rates(year):
    situation = households(
        couple(year, 60_000, region="SCOTLAND"), couple(year, 60_000, region="WALES")
    )
    expanded = Simulation(situation=situation, reform=changes(EXPANDED))
    neutral = Simulation(situation=situation, reform=changes(NEUTRAL))
    scottish_expanded = {2025: 7_934.40, 2026: 7_902.65}[year]
    scottish_split = {2025: 3_482.82, 2026: 3_451.07}[year]
    assert expanded.calculate("income_tax", year) == pytest.approx(
        [scottish_expanded, 0, 0, 6_972, 0, 0], abs=0.01
    )
    assert neutral.calculate("income_tax", year) == pytest.approx(
        [scottish_split, scottish_split, 0, 3_486, 3_486, 0], abs=0.01
    )


@pytest.mark.parametrize("year,charge", [(2025, 1_354), (2026, 1_406)])
def test_the_child_benefit_charge_follows_adjusted_net_income(year, charge):
    situation = couple(year, 80_000, freeze=False)
    baseline = Simulation(situation=situation)
    expanded = Simulation(situation=situation, reform=changes(EXPANDED))
    neutral = Simulation(situation=situation, reform=changes(NEUTRAL))
    assert baseline.calculate("CB_HITC", year).tolist() == [charge, 0, 0]
    assert expanded.calculate("CB_HITC", year).tolist() == [charge, 0, 0]
    assert neutral.calculate("CB_HITC", year).tolist() == [0, 0, 0]
    assert neutral.calculate("household_net_income", year) - baseline.calculate(
        "household_net_income", year
    ) == pytest.approx([8_460 + charge], abs=0.01)
