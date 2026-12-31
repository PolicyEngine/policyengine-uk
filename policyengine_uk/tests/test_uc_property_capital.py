"""UC financial observations, complete overrides, and countable property.

Regulations 18, 49 and 72 provide the capital limit, property valuation and
tariff. Equal shares per claimant/partner adult are a modelling convention
for household assets whose beneficial ownership is unobserved. Property
allocation is independent of other units' financial reports and depends only
on claimant and partner adult counts. The residual financial pool is shared
among units without a report, so another unit's report can change that pool
and their capital. This is an inherited convention. These cases assume the
properties incur sale expenses and have no Schedule 10 disregard. An explicit
uc_reported_capital replaces the ordinary sources before regulation 77 company
substitution.
"""

from copy import deepcopy

import numpy as np
import pytest
from hypothesis import HealthCheck, example, given, settings
from hypothesis import strategies as st

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

YEAR = 2025
PROPERTIES = (
    "other_residential_property_value",
    "non_residential_property_value",
)
DEBTS = (
    "other_residential_property_secured_debt",
    "non_residential_property_secured_debt",
)
PROPERTY_SETTINGS = settings(
    max_examples=12,
    deadline=None,
    derandomize=True,
    database=None,
)


def _annual(value):
    return value if isinstance(value, dict) else {YEAR: value}


def _situation(units=None, household=None):
    """Build one household, retaining stable person and benefit-unit ids."""
    units = [{"financial": 0}] if units is None else units
    people, benunits, members = {}, {}, []
    for i, unit in enumerate(units):
        names = []
        for j in range(unit.get("adults", 1)):
            name = f"p{i}_{j}"
            people[name] = {
                "age": {YEAR: 30},
                "is_claimant_or_partner": {YEAR: True},
            }
            names.append(name)
        for j in range(unit.get("children", 0)):
            name = f"c{i}_{j}"
            people[name] = {
                "age": {YEAR: 10},
                "is_claimant_or_partner": {YEAR: False},
            }
            names.append(name)
        benunit = {
            "members": names,
            "would_claim_uc": {YEAR: unit.get("claims_uc", True)},
        }
        if "financial" in unit:
            benunit["benunit_reported_capital"] = _annual(unit["financial"])
        if "override" in unit:
            benunit["uc_reported_capital"] = _annual(unit["override"])
        benunits[f"b{i}"] = benunit
        members.extend(names)
    return {
        "people": people,
        "benunits": benunits,
        "households": {
            "h": {
                "members": members,
                **{name: _annual(value) for name, value in (household or {}).items()},
            }
        },
    }


def _values(simulation, variable="uc_assessable_capital", year=YEAR):
    return np.asarray(simulation.calculate(variable, year))


@pytest.mark.parametrize("property_variable", PROPERTIES)
def test_reported_financial_zero_keeps_fifty_thousand_pound_property(property_variable):
    simulation = Simulation(
        situation=_situation(household={property_variable: 50_000, "savings": 0})
    )
    assert _values(simulation)[0] == 45_000
    assert not _values(simulation, "is_uc_eligible")[0]
    assert _values(simulation, "universal_credit")[0] == 0


@pytest.mark.parametrize(
    "household",
    [
        {"other_residential_property_value": 10_000},
        {"non_residential_property_value": 10_000},
        {
            "other_residential_property_value": 3_000,
            "non_residential_property_value": 7_000,
        },
    ],
)
def test_financial_observation_and_property_are_both_counted(household):
    simulation = Simulation(situation=_situation([{"financial": 6_000}], household))
    assert _values(simulation)[0] == 15_000
    assert _values(simulation, "is_uc_eligible")[0]
    assert _values(simulation, "uc_tariff_income")[0] == pytest.approx(36 * 4.35 * 12)
    assert _values(simulation, "universal_credit")[0] == pytest.approx(
        _values(simulation, "uc_standard_allowance")[0] - 36 * 4.35 * 12
    )


@pytest.mark.parametrize("override", [0, 2_000, 20_000])
def test_explicit_complete_override_replaces_financial_and_property_capital(override):
    situation = _situation(
        [{"financial": 6_000, "override": override}],
        {"savings": 50_000, "other_residential_property_value": 50_000},
    )
    situation["people"]["p0_0"]["lifetime_isa_balance"] = {YEAR: 30_000}
    simulation = Simulation(situation=situation)
    assert _values(simulation)[0] == override
    if override == 0:
        assert _values(simulation, "universal_credit")[0] == pytest.approx(
            _values(simulation, "uc_standard_allowance")[0]
        )


def test_explicit_zero_override_still_includes_regulation_77_company_capital():
    situation = _situation(
        [{"financial": 6_000, "override": 0}],
        {"savings": 12_000, "other_residential_property_value": 40_000},
    )
    situation["people"]["p0_0"].update(
        {
            "stands_as_sole_owner_or_partner_of_company": {YEAR: True},
            "owned_company_carries_on_property_business": {YEAR: True},
            "owned_company_capital": {YEAR: 8_000},
        }
    )
    simulation = Simulation(situation=situation)
    # The override replaces the ordinary financial/property assessment;
    # regulation 77 then adds the owner's £8k of company capital.
    assert _values(simulation, "uc_company_capital")[0] == 8_000
    assert _values(simulation)[0] == 8_000


def test_financial_observation_does_not_double_count_savings_investments_or_lisa():
    situation = _situation(
        [{"financial": 6_000}], {"savings": 50_000, "corporate_wealth": 30_000}
    )
    situation["people"]["p0_0"]["lifetime_isa_balance"] = {YEAR: 30_000}
    simulation = Simulation(situation=situation)
    assert _values(simulation)[0] == 6_000
    assert _values(simulation, "uc_tariff_income")[0] == 0


def test_property_is_allocated_across_all_claimant_and_partner_adults():
    simulation = Simulation(
        situation=_situation(
            [
                {"adults": 2, "financial": 0, "children": 2},
                {"financial": 0, "claims_uc": False},
            ],
            {"other_residential_property_value": 12_000},
        )
    )
    np.testing.assert_allclose(_values(simulation), [7_200, 3_600])
    assert _values(simulation).sum() == pytest.approx(10_800)


@pytest.mark.parametrize("complete_override", [0, 50_000])
def test_mixed_household_keeps_financial_and_property_pools_separate(complete_override):
    simulation = Simulation(
        situation=_situation(
            [
                {"adults": 2, "override": complete_override},
                {"financial": 6_000},
                {"financial": -1},
            ],
            {"savings": 12_000, "other_residential_property_value": 40_000},
        )
    )
    # Complete override consumes its £18k conventional property share and its
    # reported amount from the financial pool, under the inherited convention.
    missing_financial = max(0, 12_000 - 6_000 - complete_override)
    np.testing.assert_allclose(
        _values(simulation), [complete_override, 15_000, 9_000 + missing_financial]
    )
    assert _values(simulation)[1:].sum() - 6_000 - missing_financial == pytest.approx(
        18_000
    )


@pytest.mark.parametrize("financial", [None, 0, 11_000])
def test_complete_override_consumes_its_amount_from_the_household_financial_pool(
    financial,
):
    overriding_unit = {"override": 6_000}
    if financial is not None:
        overriding_unit["financial"] = financial
    simulation = Simulation(
        situation=_situation([{"financial": -1}, overriding_unit], {"savings": 12_000})
    )
    np.testing.assert_allclose(_values(simulation), [6_000, 6_000])


@pytest.mark.parametrize("other_financial", [-1, 0, 50_000])
def test_unrelated_financial_reports_do_not_change_property_ownership(other_financial):
    simulation = Simulation(
        situation=_situation(
            [{"financial": 0}, {"financial": other_financial}],
            {"other_residential_property_value": 20_000},
        )
    )
    assert _values(simulation)[0] == 9_000
    assert _values(simulation)[1] == pytest.approx(9_000 + max(0, other_financial))


@pytest.mark.parametrize(
    "reports,expected",
    [([-1, -1], [6_000, 6_000]), ([-1, 0], [12_000, 0])],
    ids=["both-missing", "second-reports-zero"],
)
def test_inherited_residual_financial_sharing_intentionally_depends_on_other_reports(
    reports, expected
):
    simulation = Simulation(
        situation=_situation(
            [{"financial": report} for report in reports],
            {"savings": 12_000},
        )
    )
    # With no reports, two adults share £12k equally. A zero report removes
    # the second unit from the residual denominator without reducing the
    # pool, so the first unit receives all £12k. This convention is intended.
    np.testing.assert_allclose(_values(simulation), expected)


def test_inherited_financial_sharing_intentionally_adds_to_property_share_change():
    household = {"savings": 12_000, "other_residential_property_value": 40_000}
    alone = Simulation(situation=_situation([{"financial": -1}], household))
    with_reporting_unit = Simulation(
        situation=_situation([{"financial": -1}, {"financial": 6_000}], household)
    )
    # Alone: £12k financial proxy + £40k * 90% property = £48k.
    # With the reporting adult: (£12k - £6k) financial proxy + £36k / 2
    # property = £24k. The reporting unit also has £6k + £18k = £24k.
    np.testing.assert_allclose(_values(alone), [48_000])
    np.testing.assert_allclose(_values(with_reporting_unit), [24_000, 24_000])
    # The intended £24k fall includes £6k from the inherited residual pool
    # as well as the £18k change in the claimant's property share.
    assert _values(alone)[0] - _values(with_reporting_unit)[0] == 24_000


def test_reporting_a_conventional_financial_share_leaves_other_units_unchanged():
    household = {"savings": 12_000, "other_residential_property_value": 12_000}
    missing = Simulation(situation=_situation([{}, {}], household))
    observed = Simulation(situation=_situation([{"financial": 6_000}, {}], household))
    np.testing.assert_allclose(_values(missing), [11_400, 11_400])
    np.testing.assert_allclose(_values(observed), _values(missing))


@pytest.mark.parametrize("financial", [None, -1])
def test_missing_financial_and_spi_style_inputs_retain_the_financial_proxy(financial):
    # SPI synthetic units have no FRS financial observation. A missing column
    # and the explicit -1 sentinel must retain the same proxy calculation.
    unit = {} if financial is None else {"financial": financial}
    situation = _situation(
        [unit],
        {
            "savings": 4_000,
            "corporate_wealth": 2_000,
            "other_residential_property_value": 10_000,
        },
    )
    situation["people"]["p0_0"]["lifetime_isa_balance"] = {YEAR: 4_000}
    # 4,000 of savings + 90% of 2,000 of shares and of 10,000 of property
    # (reg. 49(1)(a)) + 75% of the 4,000 Lifetime ISA: 4,000 + 1,800 + 9,000
    # + 3,000.
    assert _values(Simulation(situation=situation))[0] == 17_800


@pytest.mark.parametrize("financial", [-1, 0, 6_000])
def test_occupied_main_home_is_excluded(financial):
    simulation = Simulation(
        situation=_situation(
            [{"financial": financial}],
            {"main_residence_value": 500_000, "savings": 0},
        )
    )
    assert _values(simulation)[0] == max(0, financial)


@pytest.mark.parametrize(
    "property_variable,debt_variable", list(zip(PROPERTIES, DEBTS))
)
@pytest.mark.parametrize("debt,expected", [(0, 9_000), (2_000, 7_000), (20_000, 0)])
def test_property_sale_expenses_precede_secured_debt_and_zero_floor(
    property_variable, debt_variable, debt, expected
):
    simulation = Simulation(
        situation=_situation(household={property_variable: 10_000, debt_variable: debt})
    )
    assert _values(simulation)[0] == expected


def test_secured_debt_on_one_property_component_does_not_reduce_the_other():
    simulation = Simulation(
        situation=_situation(
            household={
                "other_residential_property_value": 10_000,
                "other_residential_property_secured_debt": 20_000,
                "non_residential_property_value": 10_000,
            }
        )
    )
    assert _values(simulation)[0] == 9_000


def test_property_is_valued_in_the_assessment_year():
    simulation = Simulation(
        situation=_situation(
            [{"financial": {2025: 0, 2026: 0}}],
            {
                "other_residential_property_value": {2025: 10_000, 2026: 20_000},
                "other_residential_property_secured_debt": {2025: 1_000, 2026: 2_000},
            },
        )
    )
    assert _values(simulation, year=2025)[0] == 8_000
    assert _values(simulation, year=2026)[0] == 16_000
    assert _values(simulation, year="2026-01")[0] == 16_000


@pytest.mark.parametrize(
    "capital,tariff_steps,eligible",
    [
        (6_000, 0, True),
        (6_001, 1, True),
        (6_250, 1, True),
        (6_251, 2, True),
        (16_000, 40, True),
        (16_001, 0, False),
    ],
)
@pytest.mark.parametrize(
    "property_value", [0, 5_000], ids=["cash-only", "with-property"]
)
def test_tariff_boundaries_for_cash_and_valued_property(
    capital, tariff_steps, eligible, property_value
):
    # Only the property incurs sale expenses: do not reduce cash by 10%.
    financial = capital - property_value * 0.9
    simulation = Simulation(
        situation=_situation(
            [{"financial": financial}],
            {"other_residential_property_value": property_value},
        )
    )
    assert _values(simulation)[0] == capital
    assert bool(_values(simulation, "is_uc_eligible")[0]) is eligible
    assert _values(simulation, "uc_tariff_income")[0] == pytest.approx(
        tariff_steps * 4.35 * 12
    )


@PROPERTY_SETTINGS
@given(
    financial=st.sampled_from([-1, 0, 6_000]),
    source=st.sampled_from(
        [
            "financial",
            "savings",
            "corporate_wealth",
            "lifetime_isa_balance",
            *PROPERTIES,
        ]
    ),
    amount=st.integers(0, 50_000),
    increment=st.integers(0, 50_000),
)
def test_assessable_capital_never_falls_when_a_countable_asset_increases(
    financial, source, amount, increment
):
    baseline = _situation(
        [{"financial": financial}, {"financial": -1}],
        {"savings": 10_000, "other_residential_property_value": 10_000},
    )
    if source == "financial":
        target = baseline["benunits"]["b0"]
        input_variable = "benunit_reported_capital"
    elif source == "lifetime_isa_balance":
        target = baseline["people"]["p0_0"]
        input_variable = source
    else:
        target = baseline["households"]["h"]
        input_variable = source
    target[input_variable] = {YEAR: amount}
    higher = deepcopy(baseline)
    if source == "financial":
        higher_target = higher["benunits"]["b0"]
    elif source == "lifetime_isa_balance":
        higher_target = higher["people"]["p0_0"]
    else:
        higher_target = higher["households"]["h"]
    higher_target[input_variable] = {YEAR: amount + increment}
    low_capital = _values(Simulation(situation=baseline))
    high_capital = _values(Simulation(situation=higher))
    # An observed financial increase can reduce another unit's residual
    # financial proxy; monotonicity applies to the owner of that observation.
    if source == "financial":
        assert high_capital[0] >= low_capital[0]
    else:
        assert np.all(high_capital >= low_capital - 0.01)


@PROPERTY_SETTINGS
@given(
    savings=st.integers(0, 100_000),
    financial_percent=st.integers(0, 100),
    complete_override=st.integers(0, 100_000),
    superseded_financial=st.integers(0, 100_000),
    adult_counts=st.lists(st.integers(1, 2), min_size=3, max_size=3),
)
@example(
    savings=12_000,
    financial_percent=0,
    complete_override=6_000,
    superseded_financial=0,
    adult_counts=[1, 1, 1],
)
def test_financial_allocation_conserves_pool_with_reports_and_complete_overrides(
    savings, financial_percent, complete_override, superseded_financial, adult_counts
):
    # Financial observations are compatible with the household pool. Property,
    # person-level assets and regulation 77 company substitution are absent.
    financial = savings * financial_percent // 100
    simulation = Simulation(
        situation=_situation(
            [
                {"adults": adult_counts[0], "financial": -1},
                {
                    "adults": adult_counts[1],
                    "financial": superseded_financial,
                    "override": complete_override,
                },
                {"adults": adult_counts[2], "financial": financial},
            ],
            {"savings": savings},
        )
    )
    assessed = _values(simulation)
    assert assessed[1] == complete_override
    assert assessed[2] == financial
    assert assessed.sum() <= savings + complete_override + 0.03
    # Reports replace parts of the pool; they cannot create additional capital
    # unless their combined amounts already exceed that pool.
    assert assessed.sum() <= max(savings, financial + complete_override) + 0.03


@PROPERTY_SETTINGS
@given(
    adult_counts=st.lists(st.integers(1, 2), min_size=1, max_size=4),
    residential=st.integers(0, 100_000),
    non_residential=st.integers(0, 100_000),
    override_first=st.booleans(),
)
def test_property_allocation_conserves_value_including_complete_override_shares(
    adult_counts, residential, non_residential, override_first
):
    units = [{"adults": adults, "financial": 0} for adults in adult_counts]
    if override_first:
        units[0]["override"] = 0
    simulation = Simulation(
        situation=_situation(
            units,
            {
                "other_residential_property_value": residential,
                "non_residential_property_value": non_residential,
            },
        )
    )
    total_property = (residential + non_residential) * 0.9
    expected = np.asarray(adult_counts) / sum(adult_counts) * total_property
    consumed = expected[0] if override_first else 0
    if override_first:
        expected[0] = 0
    assessed = _values(simulation)
    np.testing.assert_allclose(assessed, expected, atol=0.02)
    assert assessed.sum() + consumed == pytest.approx(total_property, abs=0.03)


@settings(PROPERTY_SETTINGS, suppress_health_check=[HealthCheck.too_slow])
@given(
    reports=st.lists(st.sampled_from([-1, 0, 6_000]), min_size=3, max_size=3),
    property_value=st.integers(0, 100_000),
    order=st.permutations([0, 1, 2]),
)
def test_capital_is_independent_of_person_and_benefit_unit_row_order(
    reports, property_value, order
):
    situation = _situation(
        [
            {"adults": 2, "financial": reports[0]},
            {"financial": reports[1]},
            {"financial": reports[2], "override": 0},
        ],
        {"savings": 12_000, "other_residential_property_value": property_value},
    )
    permuted = deepcopy(situation)
    permuted["benunits"] = {f"b{i}": permuted["benunits"][f"b{i}"] for i in order}
    for unit in permuted["benunits"].values():
        unit["members"] = list(reversed(unit["members"]))
    permuted["people"] = dict(reversed(list(permuted["people"].items())))
    permuted["households"]["h"]["members"].reverse()
    baseline = dict(
        zip(situation["benunits"], _values(Simulation(situation=situation)))
    )
    reordered = dict(zip(permuted["benunits"], _values(Simulation(situation=permuted))))
    for unit in baseline:
        assert reordered[unit] == pytest.approx(baseline[unit])


@pytest.mark.parametrize("complete_override", [0, 4_000, 10_000, 20_000])
@pytest.mark.parametrize(
    "financial_report", [None, -1, 10_000], ids=["omitted", "missing", "observed"]
)
def test_complete_override_company_holding_cannot_leak_into_missing_unit_pool(
    complete_override, financial_report
):
    owner_unit = {"override": complete_override}
    if financial_report is not None:
        owner_unit["financial"] = financial_report
    situation = _situation(
        [owner_unit, {"financial": -1}],
        {"corporate_wealth": 10_000, "savings": 6_000},
    )
    situation["people"]["p0_0"].update(
        {
            "stands_as_sole_owner_or_partner_of_company": {YEAR: True},
            "owned_company_carries_on_property_business": {YEAR: True},
            "owned_company_holding_value": {YEAR: 10_000},
            "owned_company_capital": {YEAR: 0},
        }
    )
    simulation = Simulation(situation=situation)
    assert _values(simulation, "uc_company_owner_treatment_applies")[0]
    assert _values(simulation, "uc_company_holding_disregard")[0] == 10_000
    assert _values(simulation, "uc_company_capital")[0] == 0
    # The complete override precedes regulation 77 and therefore includes its
    # owner's holding. It consumes at least that holding from the pool once,
    # including when zero or smaller than the holding, and supersedes the
    # financial observation.
    # The holding sits in corporate_wealth, which counts at 90% (reg.
    # 49(1)(a)), so it is 9,000 of countable capital and the pool is 6,000 +
    # 9,000 = 15,000.
    holding = 0.9 * 10_000
    assert _values(simulation, "household_uc_pool_company_holdings")[0] == 0
    assert _values(simulation, "household_uc_reported_financial_capital")[
        0
    ] == pytest.approx(max(complete_override, holding))
    np.testing.assert_allclose(
        _values(simulation),
        [
            max(0, complete_override - holding),
            max(0, 6_000 + holding - max(complete_override, holding)),
        ],
        atol=0.01,
    )


def test_owner_override_consumes_company_holding_once_in_twenty_thousand_savings_case():
    year = 2026
    situation = _situation(
        [{"override": {year: 10_000}}, {"financial": {year: -1}}],
        {"corporate_wealth": {year: 10_000}, "savings": {year: 20_000}},
    )
    for person in situation["people"].values():
        person["age"] = {year: 30}
        person["is_claimant_or_partner"] = {year: True}
    for unit in situation["benunits"].values():
        unit["would_claim_uc"] = {year: True}
    situation["people"]["p0_0"].update(
        {
            "stands_as_sole_owner_or_partner_of_company": {year: True},
            "owned_company_carries_on_property_business": {year: True},
            "owned_company_holding_value": {year: 10_000},
            "owned_company_capital": {year: 0},
        }
    )
    simulation = Simulation(situation=situation)
    # With corporate_wealth counted at 90% (reg. 49(1)(a)) the pool is 20,000 +
    # 9,000 = 29,000; the override consumes 10,000, leaving 19,000, and the
    # owner keeps 10,000 less the 9,000 holding.
    np.testing.assert_allclose(_values(simulation, year=year), [1_000, 19_000])
    assert _values(simulation, "universal_credit", year=year)[1] == 0


@pytest.mark.parametrize(
    ("rates", "property_capital", "total"),
    [
        ({"property_sale_cost_rate": 0}, 10_000, 20_900),
        ({"sale_expenses.rate": 0.2}, 8_000, 16_800),
        ({"property_sale_cost_rate": 0, "sale_expenses.rate": 0.2}, 10_000, 20_800),
    ],
)
def test_saved_property_sale_rate_still_applies_only_to_property(
    rates, property_capital, total
):
    year = "2026"
    sim = Simulation(
        situation={
            "people": {"adult": {"age": {year: 30}}},
            "benunits": {"unit": {"members": ["adult"]}},
            "households": {
                "household": {
                    "members": ["adult"],
                    "other_residential_property_value": {year: 10_000},
                    "non_residential_property_value": {year: 10_000},
                    "directly_held_shares": {year: 1_000},
                }
            },
        },
        reform={
            f"gov.dwp.universal_credit.means_test.capital.{name}": {year: value}
            for name, value in rates.items()
        },
    )
    assert (
        sim.calculate("uc_other_residential_property_capital", year)[0]
        == property_capital
    )
    assert (
        sim.calculate("uc_non_residential_property_capital", year)[0]
        == property_capital
    )
    assert sim.calculate("uc_assessable_capital", year)[0] == total


@pytest.mark.parametrize("report, expected", [(-1, 16_666.67), (9_000, 25_000)])
def test_sons_lifetime_isa_leaves_parents_over_uc_limit(report, expected):
    # Without a report the parents get two thirds. With one the son's
    # £12,000 x 75% accounts for all £9,000 and none of the £25,000.
    year = 2026
    sim = Simulation(
        situation={
            "people": {
                "mother": {"age": {year: 50}},
                "father": {"age": {year: 48}},
                "son": {
                    "age": {year: 40},
                    "employment_income": {year: 30_000},
                    "lifetime_isa_balance": {year: 12_000},
                },
            },
            "benunits": {
                "parents": {
                    "members": ["mother", "father"],
                    "would_claim_uc": {year: True},
                },
                "son_unit": {
                    "members": ["son"],
                    "benunit_reported_capital": {year: report},
                },
            },
            "households": {
                "home": {
                    "members": ["mother", "father", "son"],
                    "region": {year: "SOUTH_EAST"},
                    "tenure_type": {year: "RENT_FROM_COUNCIL"},
                    "rent": {year: 7_200},
                    "savings": {year: 25_000},
                }
            },
        }
    )
    assert _values(sim, "universal_credit", year)[0] == pytest.approx(0, abs=0.01)
    assert _values(sim, year=year)[0] == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize(
    "capital, steps",
    [
        (5_999.99, 0),
        (6_000, 0),
        (6_000.01, 1),
        (6_249.99, 1),
        (6_250, 1),
        (6_250.01, 2),
        (15_999.99, 40),
        (16_000, 40),
        (16_000.01, None),
    ],
)
def test_reported_lifetime_isa_preserves_other_units_tariff_steps(capital, steps):
    # Each £1,000.03 pays £750.02. Only £100 of the report draws on savings.
    situation = _situation(
        [{}, {"adults": 2, "financial": 1_600.04}], {"savings": capital + 100}
    )
    for name in ("p1_0", "p1_1"):
        situation["people"][name]["lifetime_isa_balance"] = {YEAR: 1_000.03}
    sim = Simulation(situation=situation)
    assert _values(sim)[0] == pytest.approx(capital, abs=0.01)
    assert bool(_values(sim, "is_uc_eligible")[0]) == (steps is not None)
    assert _values(sim, "uc_tariff_income")[0] == pytest.approx(
        (steps or 0) * 4.35 * 12, abs=0.01
    )


@pytest.mark.parametrize("country", ["ENGLAND", "NORTHERN_IRELAND"])
@pytest.mark.parametrize(
    "year, age, report, override, deduction",
    [
        (2017, 35, 750, -1, 0),
        (2020, 38, 900, -1, 100),  # 20% charge from 6 March 2020.
        (2021, 39, 900, -1, 150),  # 25% again from 6 April 2021.
        (2026, 60, 1_100, -1, 100),
        (2026, 44, 500, -1, 0),
        (2026, 44, 0, -1, 0),
        (2026, 44, 500, 900, 150),
        (2026, 44, 900, 0, 0),
    ],
)
def test_only_report_above_lifetime_isa_draws_on_savings(
    country, year, age, report, override, deduction
):
    sim = Simulation(
        situation={
            "people": {
                "a": {"age": {year: 35}},
                "b": {"age": {year: age}, "lifetime_isa_balance": {year: 1_000}},
            },
            "benunits": {
                "other": {"members": ["a"]},
                "holder": {
                    "members": ["b"],
                    "benunit_reported_capital": {year: report},
                    "uc_reported_capital": {year: override},
                },
            },
            "households": {
                "home": {
                    "members": ["a", "b"],
                    "country": {year: country},
                    "savings": {year: 10_000},
                }
            },
        }
    )
    assert _values(sim, "household_uc_reported_financial_capital", year)[
        0
    ] == pytest.approx(deduction, abs=0.01)
    assert _values(sim, year=year) == pytest.approx(
        [10_000 - deduction, override if override >= 0 else report], abs=0.01
    )
