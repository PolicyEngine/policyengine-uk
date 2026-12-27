"""The VAT flat rate scheme in firm_tax_change_total.

The flat rate liability depends on VAT-inclusive turnover through the
limited cost trader test (spending on relevant goods below 2% of turnover)
as well as through the percentage. firm_tax_change_total values the
reform's VAT rules at baseline rates, so it must run that test on the
baseline's turnover: a VAT rate reform alone must not move the total, even
where it turns a firm into a limited cost trader in the reform's own
simulation.

2026-27 values: VAT 20%, registration above 90,000, default flat rate 12%,
limited cost trader rate 16.5%. Weights 5 / 7 / 11:

- firm 1: 100,000 of standard-rated supplies on the scheme, with 2,450 of
  spending on relevant goods supplied. Turnover 120,000; 2% is 2,400, so it
  is not a limited cost trader: 12% x 120,000 = 14,400.
- firm 2: 2,000,000 and input VAT 100,000, normal accounting: 300,000.
- firm 3: 100,000 on the scheme, with 3,000 of input VAT on capital goods:
  14,400 - 3,000 = 11,400.
"""

import numpy as np
import pandas as pd
import pytest
from policyengine_core.periods import YEAR as ANNUAL
from policyengine_core.reforms import Reform
from policyengine_core.variables import Variable

from policyengine_uk import Microsimulation
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.entities import Firm
from policyengine_uk.utils.flat_rate_scheme import flat_rate_liability
from policyengine_uk.variables.contrib.policyengine.firm.firm_tax_change_total import (
    _vat_under_reform_rules_at_baseline_rates,
)

YEAR = 2026
FIRM_WEIGHTS = [5.0, 7.0, 11.0]
ALWAYS = "2020-01-01.2035-12-31"
VAT_RATE_REFORM = {"gov.hmrc.vat.standard_rate": {ALWAYS: 0.25}}
TURNOVER_SHARE_REFORM = {
    "gov.hmrc.vat.flat_rate.limited_cost_trader.turnover_share": {ALWAYS: 0.025}
}


def dataset() -> UKSingleYearDataset:
    return UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1, 2],
                "person_benunit_id": [1, 2],
                "person_household_id": [1, 2],
                "age": [30, 50],
                "employment_income": [20_000.0, 60_000.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1, 2]}),
        household=pd.DataFrame(
            {
                "household_id": [1, 2],
                "household_weight": [100.0, 200.0],
                "region": "LONDON",
                "rent": 0.0,
                "tenure_type": "OWNED_OUTRIGHT",
                "council_tax": 0.0,
                "corporate_sector_wealth": [100_000.0, 200_000.0],
            }
        ),
        firm=pd.DataFrame(
            {
                "firm_id": [1, 2, 3],
                "firm_weight": FIRM_WEIGHTS,
                "firm_standard_rated_supplies": [100_000.0, 2_000_000.0, 100_000.0],
                "firm_input_vat": [0.0, 100_000.0, 3_000.0],
                "firm_uses_flat_rate_scheme": [True, False, True],
                "firm_flat_rate_relevant_goods_supplied": [True, False, False],
                "firm_flat_rate_relevant_goods_expenditure": [2_450.0, 0.0, 0.0],
                "firm_flat_rate_capital_goods_input_vat": [0.0, 0.0, 3_000.0],
            }
        ),
        fiscal_year=YEAR,
    )


def change_total(simulation) -> np.ndarray:
    return np.asarray(simulation.calculate("firm_tax_change_total", YEAR))


def test_the_mirror_matches_firm_vat_without_a_reform():
    simulation = Microsimulation(dataset=dataset())
    assert np.asarray(simulation.calculate("firm_vat", YEAR)) == pytest.approx(
        [14_400, 300_000, 11_400], abs=0.01
    )
    firms = simulation.populations["firm"]
    per_firm = _vat_under_reform_rules_at_baseline_rates(firms, firms, YEAR)
    assert per_firm.tolist() == firms("firm_vat", YEAR).tolist()


def test_a_vat_rate_reform_that_flips_the_limited_cost_test_does_not_move_the_total():
    """At 25% firm 1's turnover is 125,000, so 2% is 2,500 and its 2,450 of
    spending makes it a limited cost trader at 16.5% in the reform. At
    baseline rates it is not, so the rule change is 0, not 5 x (16.5% -
    12%) x 120,000 = 27,000."""
    simulation = Microsimulation(dataset=dataset(), reform=VAT_RATE_REFORM)
    assert simulation.calculate("firm_flat_rate_limited_cost_trader", YEAR).tolist()[0]
    assert np.asarray(
        simulation.calculate("firm_flat_rate_percentage", YEAR)
    ) == pytest.approx([0.165, 0.12, 0.12])
    assert not simulation.baseline.calculate(
        "firm_flat_rate_limited_cost_trader", YEAR
    ).tolist()[0]
    assert change_total(simulation) == pytest.approx([0, 0], abs=0.1)


def test_a_limited_cost_test_reform_reaches_the_total():
    """At 2.5%, 3,000 of 120,000, firm 1 is a limited cost trader: (16.5%
    - 12%) x 120,000 = 5,400, x 5 = 27,000. Firm 3 has no spending supplied,
    so its test is not computed."""
    simulation = Microsimulation(dataset=dataset(), reform=TURNOVER_SHARE_REFORM)
    assert change_total(simulation) == pytest.approx([27_000, 27_000], abs=0.1)


def test_a_supplied_flat_rate_percentage_stands_in_the_mirror():
    data = dataset()
    data.firm["firm_flat_rate_percentage"] = [0.12, 0.12, 0.12]
    simulation = Microsimulation(dataset=data, reform=TURNOVER_SHARE_REFORM)
    assert change_total(simulation) == pytest.approx([0, 0], abs=0.1)


def test_a_supplied_limited_cost_trader_flag_stands_in_the_mirror():
    """Firm 1 supplied as not a limited cost trader stays at 12% after the
    reform."""
    data = dataset()
    data.firm["firm_flat_rate_limited_cost_trader"] = [False, False, False]
    simulation = Microsimulation(dataset=data, reform=TURNOVER_SHARE_REFORM)
    assert change_total(simulation) == pytest.approx([0, 0], abs=0.1)


def test_a_lower_leaving_limit_applies_unless_expected_income_is_supplied():
    """With the leaving limit cut to 150,000, continuing member firm 3 at
    130,000 x 1.2 = 156,000 leaves when its expected income is not supplied,
    and stays when it is supplied as 156,000, at most 191,500 (reg 55M(2))."""
    reform = {"gov.hmrc.vat.flat_rate.leave_threshold": {ALWAYS: 150_000}}
    data = dataset()
    data.firm.loc[2, "firm_standard_rated_supplies"] = 130_000.0
    data.firm["firm_flat_rate_scheme_continuing_member"] = [True, False, True]
    simulation = Microsimulation(dataset=data, reform=reform)
    assert simulation.calculate("firm_flat_rate_scheme_eligible", YEAR).tolist() == [
        True,
        False,
        False,
    ]
    data = dataset()
    data.firm.loc[2, "firm_standard_rated_supplies"] = 130_000.0
    data.firm["firm_flat_rate_scheme_continuing_member"] = [True, False, True]
    data.firm["firm_flat_rate_expected_income_next_year"] = [
        np.inf,
        np.inf,
        156_000.0,
    ]
    simulation = Microsimulation(dataset=data, reform=reform)
    assert simulation.calculate("firm_flat_rate_scheme_eligible", YEAR).tolist() == [
        True,
        False,
        True,
    ]


def test_an_infinite_expected_income_saves_and_reloads(tmp_path):
    """A supplied infinite firm_flat_rate_expected_income_next_year saves
    and loads, and firm 3, a continuing member
    expected to have 150,000, stays in at 240,000 (reg 55M(2))."""
    data = dataset()
    data.firm.loc[2, "firm_standard_rated_supplies"] = 200_000.0
    data.firm["firm_flat_rate_scheme_continuing_member"] = [False, False, True]
    data.firm["firm_flat_rate_expected_income_next_year"] = [
        np.inf,
        np.inf,
        150_000.0,
    ]
    data.validate()
    path = str(tmp_path / "flat_rate.h5")
    data.save(path)
    simulation = Microsimulation(dataset=UKSingleYearDataset(file_path=path))
    assert simulation.calculate(
        "firm_flat_rate_expected_income_next_year", YEAR
    ).tolist() == [np.inf, np.inf, 150_000]
    assert simulation.calculate("firm_flat_rate_scheme_eligible", YEAR).tolist() == [
        True,
        False,
        True,
    ]
    # 12% x 240,000 - 3,000 = 25,800.
    assert np.asarray(simulation.calculate("firm_vat", YEAR))[2] == pytest.approx(
        25_800, abs=0.01
    )


def test_the_default_sector_rate_equals_the_any_other_activity_rate():
    """The 12% for any other activity is held twice: default_sector_rate,
    for a firm with no category and an unknown SIC section, and the
    ANY_OTHER_ACTIVITY row of category_rate. They must agree wherever both
    exist, from 4 January 2011."""
    from policyengine_uk import CountryTaxBenefitSystem

    flat_rate = CountryTaxBenefitSystem().parameters.gov.hmrc.vat.flat_rate
    default = flat_rate.default_sector_rate
    any_other = flat_rate.category_rate.ANY_OTHER_ACTIVITY
    dates = {
        value.instant_str
        for value in default.values_list + any_other.values_list
        if value.instant_str >= "2011-01-04"
    } | {f"{year}-04-30" for year in range(2011, 2041)}
    assert dates
    for date in sorted(dates):
        assert default(date) == any_other(date) == pytest.approx(0.12), date


class firm_flat_rate_percentage(Variable):
    entity = Firm
    definition_period = ANNUAL
    value_type = float

    def formula(firm, period, parameters):
        return np.full(firm.count, 0.10)


class firm_flat_rate_expected_income_next_year(Variable):
    entity = Firm
    definition_period = ANNUAL
    value_type = float

    def formula(firm, period, parameters):
        return np.full(firm.count, 150_000.0)


class percentage_reform(Reform):
    def apply(self):
        self.update_variable(firm_flat_rate_percentage)


class expected_income_reform(Reform):
    def apply(self):
        self.update_variable(firm_flat_rate_expected_income_next_year)


def neutralising(variable):
    class reform(Reform):
        def apply(self):
            self.neutralize_variable(variable)

    return reform


def weighted_vat_change(simulation) -> float:
    reform = np.asarray(simulation.calculate("firm_vat", YEAR)).astype(float)
    baseline = np.asarray(simulation.baseline.calculate("firm_vat", YEAR))
    weights = np.asarray(simulation.calculate("firm_weight", YEAR)).astype(float)
    return float(((reform - baseline) * weights).sum())


def weighted_incidence(simulation) -> float:
    incidence = np.asarray(simulation.calculate("firm_tax_incidence", YEAR))
    weights = np.asarray(simulation.calculate("household_weight", YEAR))
    return float((incidence.astype(float) * weights).sum())


def single_firm_dataset() -> UKSingleYearDataset:
    """One firm of weight 1 with 100,000 of standard-rated supplies on the
    scheme, owned by one household of weight 1."""
    return UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": [1],
                "age": [40],
                "employment_income": [30_000.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "household_weight": [1.0],
                "region": "LONDON",
                "rent": 0.0,
                "tenure_type": "OWNED_OUTRIGHT",
                "council_tax": 0.0,
                "corporate_sector_wealth": [100_000.0],
            }
        ),
        firm=pd.DataFrame(
            {
                "firm_id": [1],
                "firm_weight": [1.0],
                "firm_standard_rated_supplies": [100_000.0],
                "firm_uses_flat_rate_scheme": [True],
            }
        ),
        fiscal_year=YEAR,
    )


def test_a_structural_percentage_reform_reaches_the_total_and_incidence():
    """A reform that gives firm_flat_rate_percentage a formula of 10% cuts
    the firm's VAT from 12% x 120,000 = 14,400 to 12,000. The total and its
    capital incidence carry the -2,400, not 0."""
    simulation = Microsimulation(
        dataset=single_firm_dataset(), reform=percentage_reform
    )
    assert np.asarray(simulation.calculate("firm_vat", YEAR)) == pytest.approx(
        [12_000], abs=0.01
    )
    assert weighted_vat_change(simulation) == pytest.approx(-2_400, abs=0.01)
    assert change_total(simulation) == pytest.approx([-2_400], abs=0.01)
    assert weighted_incidence(simulation) == pytest.approx(-2_400, abs=0.01)


def test_a_structural_percentage_reform_matches_firm_vat_in_a_population():
    """Firms 1 and 3 drop from 12% to 10% of 120,000: -2,400 each, so -2,400
    x (5 + 11) = -38,400."""
    simulation = Microsimulation(dataset=dataset(), reform=percentage_reform)
    assert weighted_vat_change(simulation) == pytest.approx(-38_400, abs=0.1)
    assert change_total(simulation) == pytest.approx([-38_400, -38_400], abs=0.1)
    assert weighted_incidence(simulation) == pytest.approx(-38_400, abs=0.1)


def test_a_neutralised_limited_cost_trader_flag_reaches_the_total():
    """With 2,000 of relevant goods, under 2% of 120,000, firm 1 is a
    limited cost trader at 16.5%. Neutralised, the flag is false and firm 1
    pays 12%: -4.5% x 120,000 x 5 = -27,000."""
    data = dataset()
    data.firm["firm_flat_rate_relevant_goods_expenditure"] = [2_000.0, 0.0, 0.0]
    simulation = Microsimulation(
        dataset=data, reform=neutralising("firm_flat_rate_limited_cost_trader")
    )
    assert simulation.baseline.calculate(
        "firm_flat_rate_limited_cost_trader", YEAR
    ).tolist() == [True, False, False]
    assert weighted_vat_change(simulation) == pytest.approx(-27_000, abs=0.1)
    assert change_total(simulation) == pytest.approx([-27_000, -27_000], abs=0.1)


def continuing_member_over_the_leaving_limit() -> UKSingleYearDataset:
    """Firm 3, a continuing member, at 200,000 x 1.2 = 240,000 is over the
    230,000 leaving limit: on normal accounting it owes 40,000 - 3,000 =
    37,000, and on the scheme 12% x 240,000 - 3,000 = 25,800."""
    data = dataset()
    data.firm.loc[2, "firm_standard_rated_supplies"] = 200_000.0
    data.firm["firm_flat_rate_scheme_continuing_member"] = [False, False, True]
    return data


def test_a_reformed_expected_income_formula_keeps_a_member_in():
    """The reform expects 150,000 next year, at most 191,500 (reg 55M(2)),
    so firm 3 stays on the scheme: (25,800 - 37,000) x 11 = -123,200."""
    simulation = Microsimulation(
        dataset=continuing_member_over_the_leaving_limit(),
        reform=expected_income_reform,
    )
    assert simulation.calculate("firm_flat_rate_scheme_eligible", YEAR).tolist() == [
        True,
        False,
        True,
    ]
    assert weighted_vat_change(simulation) == pytest.approx(-123_200, abs=0.1)
    assert change_total(simulation) == pytest.approx([-123_200, -123_200], abs=0.1)


def test_a_neutralised_expected_income_takes_away_the_exception():
    """Supplied as 150,000, firm 3's expected income keeps it in at
    baseline. Neutralised, it is not known, so firm 3 leaves:
    (37,000 - 25,800) x 11 = 123,200."""
    data = continuing_member_over_the_leaving_limit()
    data.firm["firm_flat_rate_expected_income_next_year"] = [
        np.inf,
        np.inf,
        150_000.0,
    ]
    simulation = Microsimulation(
        dataset=data,
        reform=neutralising("firm_flat_rate_expected_income_next_year"),
    )
    assert simulation.baseline.calculate(
        "firm_flat_rate_scheme_eligible", YEAR
    ).tolist() == [True, False, True]
    assert simulation.calculate("firm_flat_rate_scheme_eligible", YEAR).tolist() == [
        True,
        False,
        False,
    ]
    assert weighted_vat_change(simulation) == pytest.approx(123_200, abs=0.1)
    assert change_total(simulation) == pytest.approx([123_200, 123_200], abs=0.1)


class firm_vat_flat_rate_liability(Variable):
    """The model's own liability, in a formula of another code object."""

    entity = Firm
    definition_period = ANNUAL
    value_type = float

    def formula(firm, period, parameters):
        return flat_rate_liability(
            firm,
            period,
            firm("firm_flat_rate_percentage", period),
            firm("firm_flat_rate_turnover", period),
        )


class same_liability_reform(Reform):
    def apply(self):
        self.update_variable(firm_vat_flat_rate_liability)


class firm_flat_rate_turnover(Variable):
    """Turnover without zero-rated and exempt supplies."""

    entity = Firm
    definition_period = ANNUAL
    value_type = float
    adds = [
        "firm_standard_rated_supplies",
        "firm_reduced_rated_supplies",
        "firm_output_vat",
    ]


class turnover_reform(Reform):
    def apply(self):
        self.update_variable(firm_flat_rate_turnover)


class firm_vat_liability_if_registered(Variable):
    entity = Firm
    definition_period = ANNUAL
    value_type = float

    def formula(firm, period, parameters):
        return np.zeros(firm.count)


class no_liability_reform(Reform):
    def apply(self):
        self.update_variable(firm_vat_liability_if_registered)


def test_a_redefinition_that_keeps_the_law_leaves_a_rate_reform_at_0():
    """The liability given again in the same terms, with a 25% standard
    rate, changes only the rate, which household vat carries."""
    simulation = Microsimulation(
        dataset=dataset(), reform=(VAT_RATE_REFORM, same_liability_reform)
    )
    assert weighted_vat_change(simulation) != pytest.approx(0, abs=1)
    assert change_total(simulation) == pytest.approx([0, 0], abs=0.1)


def test_a_percentage_reform_with_a_rate_reform_counts_the_percentage_at_baseline_rates():
    """10% in place of 12% on the baseline's 120,000: -2,400 x (5 + 11)."""
    simulation = Microsimulation(
        dataset=dataset(), reform=(VAT_RATE_REFORM, percentage_reform)
    )
    assert change_total(simulation) == pytest.approx([-38_400, -38_400], abs=0.1)


def test_a_redefined_turnover_reaches_the_total():
    """With 10,000 of zero-rated supplies, firms 1 and 3 have 130,000 of
    turnover at baseline: firm 1's 2,450 of relevant goods is under 2,600,
    so it pays 16.5% x 130,000 = 21,450, and firm 3 pays 12% x 130,000 -
    3,000 = 12,600. Leaving the zero-rated supplies out gives 120,000: firm
    1 is no longer a limited cost trader (2,450 is not under 2,400) and pays
    14,400, and firm 3 pays 11,400. -7,050 x 5 - 1,200 x 11 = -48,450."""
    data = dataset()
    data.firm["firm_zero_rated_supplies"] = [10_000.0, 10_000.0, 10_000.0]
    simulation = Microsimulation(dataset=data, reform=turnover_reform)
    change = weighted_vat_change(simulation)
    assert change == pytest.approx(-48_450, abs=0.1)
    assert change_total(simulation) == pytest.approx([change, change], abs=0.1)


def test_a_redefined_liability_if_registered_reaches_the_total():
    """No liability for registered firms takes away all of their VAT."""
    simulation = Microsimulation(dataset=dataset(), reform=no_liability_reform)
    change = weighted_vat_change(simulation)
    assert change == pytest.approx(-(5 * 14_400 + 7 * 300_000 + 11 * 11_400), abs=1)
    assert change_total(simulation) == pytest.approx([change, change], abs=1)


def test_a_rate_reform_keeps_a_partly_supplied_percentage_at_0():
    """Firm 1 supplies 10%; firms 2 and 3 do not, so they keep the computed
    12%. A rate reform alone leaves the total at 0."""
    data = dataset()
    data.firm["firm_flat_rate_percentage"] = [0.10, np.nan, np.nan]
    simulation = Microsimulation(dataset=data, reform=VAT_RATE_REFORM)
    assert np.asarray(
        simulation.baseline.calculate("firm_flat_rate_percentage", YEAR)
    ) == pytest.approx([0.10, 0.12, 0.12])
    assert change_total(simulation) == pytest.approx([0, 0], abs=0.1)


def boundary_dataset() -> UKSingleYearDataset:
    """Three firms on the scheme at the limited cost trader boundary: 2,400
    of relevant goods on 120,000.10 of turnover (limited cost); 2,400.02 on
    120,001.00, 2% exactly (not); and 3,000 on 150,000.01 (limited cost)."""
    data = dataset()
    data.firm["firm_standard_rated_supplies"] = [100_000.0, 100_000.45, 125_000.0]
    data.firm["firm_zero_rated_supplies"] = [0.10, 0.46, 0.01]
    data.firm["firm_input_vat"] = [0.0, 0.0, 0.0]
    data.firm["firm_uses_flat_rate_scheme"] = [True, True, True]
    data.firm["firm_flat_rate_relevant_goods_supplied"] = [True, True, True]
    data.firm["firm_flat_rate_relevant_goods_expenditure"] = [
        2_400.0,
        2_400.02,
        3_000.0,
    ]
    data.firm["firm_flat_rate_capital_goods_input_vat"] = [0.0, 0.0, 0.0]
    return data


@pytest.mark.parametrize(
    "reform",
    [
        VAT_RATE_REFORM,
        {"gov.hmrc.vat.registration.threshold": {ALWAYS: 85_000}},
    ],
)
def test_firms_at_the_limited_cost_boundary_add_nothing_to_another_reform(reform):
    """At baseline rates the firms keep their limited cost trader status
    under a reform of the VAT rate (worked out in a branch at baseline
    rates) or of registration (which leaves them registered)."""
    simulation = Microsimulation(dataset=boundary_dataset(), reform=reform)
    assert simulation.baseline.calculate(
        "firm_flat_rate_limited_cost_trader", YEAR
    ).tolist() == [True, False, True]
    assert change_total(simulation) == pytest.approx([0, 0], abs=0.01)


def with_capital_goods_sales() -> UKSingleYearDataset:
    """Firms 1 and 3 sell a van, whose input VAT they claimed, for 6,000
    excluding VAT: 20% x 6,000 = 1,200 more VAT each, outside the flat rate
    (reg 55C(4)). Firm 2, off the scheme, has no such sale."""
    data = dataset()
    data.firm["firm_flat_rate_capital_goods_sales"] = [6_000.0, 0.0, 6_000.0]
    return data


def test_capital_goods_sales_default_to_zero():
    from policyengine_uk import CountryTaxBenefitSystem

    variable = CountryTaxBenefitSystem().variables["firm_flat_rate_capital_goods_sales"]
    assert variable.default_value == 0
    assert variable.hidden_input


def test_the_mirror_matches_firm_vat_with_capital_goods_sales():
    """14,400 + 1,200 = 15,600 and 11,400 + 1,200 = 12,600."""
    simulation = Microsimulation(dataset=with_capital_goods_sales())
    assert np.asarray(simulation.calculate("firm_vat", YEAR)) == pytest.approx(
        [15_600, 300_000, 12_600], abs=0.01
    )
    firms = simulation.populations["firm"]
    per_firm = _vat_under_reform_rules_at_baseline_rates(firms, firms, YEAR)
    assert per_firm.tolist() == firms("firm_vat", YEAR).tolist()


def test_a_standard_rate_reform_moves_the_sale_vat_but_not_the_total():
    """At 25% firm 3's sale carries 1,500 of VAT, not 1,200: its VAT is 12%
    x 125,000 - 3,000 + 1,500 = 13,500, against 12,600 at baseline. Firm 1
    becomes a limited cost trader: 16.5% x 125,000 + 1,500 = 22,125. The
    total holds VAT rates at baseline, as household vat carries rate
    changes, so its VAT at baseline rates is the baseline's and the total
    stays 0."""
    simulation = Microsimulation(
        dataset=with_capital_goods_sales(), reform=VAT_RATE_REFORM
    )
    assert np.asarray(simulation.calculate("firm_vat", YEAR)) == pytest.approx(
        [22_125, 400_000, 13_500], abs=0.01
    )
    assert np.asarray(simulation.baseline.calculate("firm_vat", YEAR)) == (
        pytest.approx([15_600, 300_000, 12_600], abs=0.01)
    )
    firms = simulation.populations["firm"]
    baseline_firms = simulation.baseline.populations["firm"]
    assert _vat_under_reform_rules_at_baseline_rates(
        firms, baseline_firms, YEAR
    ) == pytest.approx([15_600, 300_000, 12_600], abs=0.01)
    assert change_total(simulation) == pytest.approx([0, 0], abs=0.1)


def test_a_rate_and_percentage_reform_counts_only_the_percentage():
    """10% in place of 12%, with a 25% standard rate: the sale VAT is taken
    at the baseline's 20% in both, so the total is -2,400 x (5 + 11) =
    -38,400."""
    simulation = Microsimulation(
        dataset=with_capital_goods_sales(),
        reform=(VAT_RATE_REFORM, percentage_reform),
    )
    assert change_total(simulation) == pytest.approx([-38_400, -38_400], abs=0.1)


def test_a_percentage_reform_leaves_the_sale_vat_in_both_simulations():
    """The 1,200 is in the reform and the baseline, so the change is still
    -2,400 x (5 + 11) = -38,400."""
    simulation = Microsimulation(
        dataset=with_capital_goods_sales(), reform=percentage_reform
    )
    assert np.asarray(simulation.calculate("firm_vat", YEAR)) == pytest.approx(
        [13_200, 300_000, 10_200], abs=0.01
    )
    assert weighted_vat_change(simulation) == pytest.approx(-38_400, abs=0.1)
    assert change_total(simulation) == pytest.approx([-38_400, -38_400], abs=0.1)


def test_a_neutralised_capital_goods_sale_reaches_the_total():
    """Neutralised, the sales are 0: -1,200 x (5 + 11) = -19,200."""
    simulation = Microsimulation(
        dataset=with_capital_goods_sales(),
        reform=neutralising("firm_flat_rate_capital_goods_sales"),
    )
    assert weighted_vat_change(simulation) == pytest.approx(-19_200, abs=0.1)
    assert change_total(simulation) == pytest.approx([-19_200, -19_200], abs=0.1)


def test_a_member_that_leaves_the_scheme_keeps_the_sale_vat():
    """With the leaving limit cut to 150,000, continuing member firm 3 at
    156,000 leaves the scheme. On normal accounting it owes 26,000 - 3,000 +
    1,200 = 24,200, against 12% x 156,000 - 3,000 + 1,200 = 16,920 on the
    scheme: (24,200 - 16,920) x 11 = 80,080. The sale is charged either
    way."""
    reform = {"gov.hmrc.vat.flat_rate.leave_threshold": {ALWAYS: 150_000}}
    data = with_capital_goods_sales()
    data.firm.loc[2, "firm_standard_rated_supplies"] = 130_000.0
    data.firm["firm_flat_rate_scheme_continuing_member"] = [True, False, True]
    simulation = Microsimulation(dataset=data, reform=reform)
    assert weighted_vat_change(simulation) == pytest.approx(80_080, abs=0.1)
    assert change_total(simulation) == pytest.approx([80_080, 80_080], abs=0.1)


def test_a_standard_rate_reform_moves_normal_accounting_sale_vat_but_not_the_total():
    """Firm 2, on normal accounting, sells a van for 6,000. At 25% its VAT
    is 2,000,000 x 25% - 100,000 + 1,500 = 401,500, against 300,000 + 1,200
    = 301,200 at baseline. The total holds VAT rates at baseline, so it
    stays 0."""
    data = dataset()
    data.firm["firm_flat_rate_capital_goods_sales"] = [0.0, 6_000.0, 0.0]
    simulation = Microsimulation(dataset=data, reform=VAT_RATE_REFORM)
    assert np.asarray(simulation.calculate("firm_vat", YEAR))[1] == pytest.approx(
        401_500, abs=0.01
    )
    assert np.asarray(simulation.baseline.calculate("firm_vat", YEAR))[
        1
    ] == pytest.approx(301_200, abs=0.01)
    assert np.asarray(simulation.baseline.calculate("firm_output_vat", YEAR))[
        1
    ] == pytest.approx(400_000, abs=0.01)
    assert change_total(simulation) == pytest.approx([0, 0], abs=0.1)
