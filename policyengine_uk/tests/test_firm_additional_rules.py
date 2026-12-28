"""Tests for the firm rules added in the fourth audit: reform-to-incidence
tests, and a check of every firm input's visibility and the new inputs'
defaults (default-inertness itself rests on the full YAML suite).

Each test reforms one parameter of a new rule and checks that the weighted
change reaches ``firm_tax_change_total`` and that household
``firm_tax_incidence`` sums (weighted) to it, or, for rules whose rates reach
households elsewhere, that it does not.
"""

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data import UKSingleYearDataset

YEAR = 2026
HOUSEHOLD_WEIGHTS = [100.0, 200.0]
FIRM_WEIGHTS = [5.0, 7.0, 11.0]
ALWAYS = "2020-01-01.2035-12-31"


def dataset(**firm_columns) -> UKSingleYearDataset:
    firm = {
        "firm_id": [1, 2, 3],
        "firm_weight": FIRM_WEIGHTS,
        "firm_taxable_trading_profit": [1_000_000.0, 100_000.0, 40_000.0],
        "firm_paybill": [2_000_000.0, 300_000.0, 0.0],
        "firm_employees": [40.0, 8.0, 0.0],
    }
    firm.update(firm_columns)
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
                "household_weight": HOUSEHOLD_WEIGHTS,
                "region": "LONDON",
                "rent": 0.0,
                "tenure_type": "OWNED_OUTRIGHT",
                "council_tax": 0.0,
                "corporate_sector_wealth": [100_000.0, 200_000.0],
            }
        ),
        firm=pd.DataFrame(firm),
        fiscal_year=YEAR,
    )


def change_total_and_incidence(data, reform):
    simulation = Microsimulation(dataset=data, reform=reform)
    total = np.asarray(simulation.calculate("firm_tax_change_total", YEAR))
    incidence = np.asarray(simulation.calculate("firm_tax_incidence", YEAR))
    return simulation, total, (incidence * HOUSEHOLD_WEIGHTS).sum()


def test_soft_drinks_levy_rate_reform_reaches_firm_incidence():
    # 2026-27 higher rate 27.8p. Firm 1 has 2m litres, firm 2 500,000 (a
    # small producer), firm 3 none. At 30p: 2,000,000 x 0.022 = 44,000 for
    # firm 1 only; 5 x 44,000 = 220,000.
    data = dataset(firm_sdil_litres_higher_rate=[2_000_000.0, 500_000.0, 0.0])
    _, total, incidence = change_total_and_incidence(
        data,
        {"gov.hmrc.soft_drinks_industry_levy.rate.higher": {ALWAYS: 0.30}},
    )
    assert total == pytest.approx([220_000, 220_000], abs=1)
    assert incidence == pytest.approx(220_000, abs=1)


def test_plastic_packaging_tax_rate_reform_reaches_firm_incidence():
    # 2026-27 rate 228.82. Firm 1 100 tonnes, firm 2 8 tonnes (under the
    # registration threshold), firm 3 20 tonnes. At 300: (300 - 228.82) x
    # 100 = 7,118 and x 20 = 1,423.6; 5 x 7,118 + 11 x 1,423.6 = 51,249.6.
    data = dataset(firm_plastic_packaging_tonnes_chargeable=[100.0, 8.0, 20.0])
    _, total, incidence = change_total_and_incidence(
        data, {"gov.hmrc.plastic_packaging_tax.rate": {ALWAYS: 300}}
    )
    assert total == pytest.approx([51_249.6, 51_249.6], abs=1)
    assert incidence == pytest.approx(51_249.6, abs=1)


def test_partial_exemption_de_minimis_limit_reaches_firm_incidence():
    # Firm 2: 150,000 standard-rated and 50,000 exempt supplies, 30,000 of
    # input VAT: exempt input tax 7,500 is within the
    # 7,500 limit, so it recovers all 30,000. With the limits at 0 both
    # tests fail and it recovers 75%: VAT rises by 7,500; 7 x 7,500 = 52,500.
    data = dataset(
        firm_standard_rated_supplies=[0.0, 150_000.0, 0.0],
        firm_exempt_supplies=[0.0, 50_000.0, 0.0],
        firm_input_vat=[0.0, 30_000.0, 0.0],
    )
    simulation, total, incidence = change_total_and_incidence(
        data,
        {
            "gov.hmrc.vat.partial_exemption.de_minimis.monthly_limit": {ALWAYS: 0},
            "gov.hmrc.vat.partial_exemption.de_minimis.simplified.monthly_limit": {
                ALWAYS: 0
            },
        },
    )
    baseline_vat = np.asarray(simulation.baseline.calculate("firm_vat", YEAR))
    assert baseline_vat[1] == pytest.approx(0, abs=0.01)
    assert total == pytest.approx([52_500, 52_500], abs=1)
    assert incidence == pytest.approx(52_500, abs=1)


def test_secondary_rate_reform_reaches_class_1b_and_termination_class_1a():
    # Firm 1: PSA earnings 60,000 and tax 40,000; termination awards 130,000
    # for one employee. Raising the secondary rate from 15% to 16% adds 1% x
    # 100,000 = 1,000 of Class 1B and 1% x 100,000 = 1,000 of termination
    # Class 1A, both firm-only: 5 x 2,000 = 10,000. Firm 1's own employer NIC
    # also rises, but that reaches households through ni_employer, and the
    # change in its Employment Allowance is 0 (it stays at 10,500).
    data = dataset(
        firm_psa_chargeable_earnings=[60_000.0, 0.0, 0.0],
        firm_psa_income_tax=[40_000.0, 0.0, 0.0],
        firm_termination_awards=[130_000.0, 0.0, 0.0],
        firm_termination_award_recipients=[1, 0, 0],
    )
    simulation, total, incidence = change_total_and_incidence(
        data,
        {
            "gov.hmrc.national_insurance.class_1.employer_scale[1].rate": {
                ALWAYS: 0.16
            },
        },
    )
    change = np.asarray(simulation.calculate("firm_class_1b_ni", YEAR)) - np.asarray(
        simulation.baseline.calculate("firm_class_1b_ni", YEAR)
    )
    assert change == pytest.approx([1_000, 0, 0], abs=0.5)
    # Firm 2's allowance: (300,000 - 8 x 5,000) x 15% = 39,000 > 10,500, so
    # it is unchanged too.
    assert total == pytest.approx([10_000, 10_000], abs=5)
    assert incidence == pytest.approx(10_000, abs=5)


def test_levy_rate_reform_reaches_incidence_through_off_payroll_payments():
    # Firm 2: paybill 300,000 plus 3,000,000 of deemed payments. Levy at 0.5%:
    # 16,500 - 15,000 = 1,500; at 1%: 33,000 - 15,000 = 18,000. Firm 1:
    # 10,000 under the allowance, then 20,000 - 15,000 = 5,000.
    # 5 x 5,000 + 7 x 16,500 = 140,500.
    data = dataset(firm_off_payroll_deemed_payments=[0.0, 3_000_000.0, 0.0])
    _, total, incidence = change_total_and_incidence(
        data, {"gov.hmrc.apprenticeship_levy.rate": {ALWAYS: 0.01}}
    )
    assert total == pytest.approx([140_500, 140_500], abs=1)
    assert incidence == pytest.approx(140_500, abs=1)


def test_off_payroll_ni_is_not_firm_only():
    # A rise in the secondary rate changes firm 2's off-payroll NIC but not
    # firm_only_tax, since the rate reaches households through ni_employer.
    data = dataset(
        firm_off_payroll_deemed_payments=[0.0, 100_000.0, 0.0],
        firm_off_payroll_deemed_workers=[0, 2, 0],
    )
    simulation = Microsimulation(
        dataset=data,
        reform={
            "gov.hmrc.national_insurance.class_1.employer_scale[1].rate": {ALWAYS: 0.16}
        },
    )
    off_payroll = np.asarray(simulation.calculate("firm_off_payroll_employer_ni", YEAR))
    assert off_payroll[1] == pytest.approx(0.16 * 90_000, abs=0.5)
    only = np.asarray(simulation.calculate("firm_only_tax", YEAR)) - np.asarray(
        simulation.baseline.calculate("firm_only_tax", YEAR)
    )
    assert only == pytest.approx([0, 0, 0], abs=0.01)


def test_group_relief_changes_a_main_rate_reform_total():
    # Firm 1 claims 600,000 of group relief, leaving 400,000 of profit. A
    # main rate rise from 25% to 26% then adds 1% x 400,000 = 4,000 for firm
    # 1 and 1% x 100,000 = 1,000 for firm 2: 5 x 4,000 + 7 x 1,000 = 27,000.
    data = dataset(firm_group_relief_claimed=[600_000.0, 0.0, 0.0])
    _, total, incidence = change_total_and_incidence(
        data, {"gov.hmrc.corporation_tax.main_rate": {ALWAYS: 0.26}}
    )
    assert total == pytest.approx([27_000, 27_000], abs=1)
    assert incidence == pytest.approx(27_000, abs=1)


def test_northern_ireland_regional_rate_reform_reaches_firm_incidence():
    # Firm 3 is in Belfast with a net annual value of 30,000; 2026-27
    # regional rate 0.3079. At 0.40: 30,000 x 0.0921 = 2,763; 11 x 2,763 =
    # 30,393. Firms 1 and 2 are in London with no rateable value.
    data = dataset(
        firm_region=["LONDON", "LONDON", "NORTHERN_IRELAND"],
        firm_northern_ireland_district=["UNKNOWN", "UNKNOWN", "BELFAST"],
        firm_rateable_value=[0.0, 0.0, 30_000.0],
    )
    simulation, total, incidence = change_total_and_incidence(
        data,
        {"gov.hmrc.business_rates.northern_ireland.regional_rate": {ALWAYS: 0.40}},
    )
    baseline = np.asarray(simulation.baseline.calculate("firm_business_rates", YEAR))
    assert baseline == pytest.approx([0, 0, 19_508.64], abs=0.1)
    assert total == pytest.approx([30_393, 30_393], abs=1)
    assert incidence == pytest.approx(30_393, abs=1)


def test_patent_box_special_rate_reform_reaches_firm_incidence():
    # Firm 1: profit 1,000,000 with 400,000 of relevant IP profits, 2026-27.
    # Baseline deduction 400,000 x 15/25 = 240,000. With a 15% special rate:
    # 400,000 x 10/25 = 160,000, so 80,000 more profit at 25% = 20,000;
    # 5 x 20,000 = 100,000.
    data = dataset(firm_relevant_ip_profits=[400_000.0, 0.0, 0.0])
    _, total, incidence = change_total_and_incidence(
        data, {"gov.hmrc.corporation_tax.patent_box.special_ip_rate": {ALWAYS: 0.15}}
    )
    assert total == pytest.approx([100_000, 100_000], abs=1)
    assert incidence == pytest.approx(100_000, abs=1)


@pytest.mark.parametrize(
    "column, values, parameter, value, expected",
    [
        # Firm 1: 100m of RPD profits. 5% instead of 4% on 75m: 750,000; x 5.
        (
            "firm_rpd_profits",
            [100_000_000.0, 0.0, 0.0],
            "gov.hmrc.residential_property_developer_tax.rate",
            0.05,
            3_750_000,
        ),
        # Firm 2: 100m of UK digital services revenues in a group with 600m
        # worldwide (supplied below). 3% instead of 2% on 75m: 750,000; x 7.
        (
            "firm_uk_digital_services_revenues",
            [0.0, 100_000_000.0, 0.0],
            "gov.hmrc.digital_services_tax.rate",
            0.03,
            5_250_000,
        ),
        # Firm 3: 1m of levy profits. 40% instead of 38%: 20,000; x 11.
        (
            "firm_epl_profits",
            [0.0, 0.0, 1_000_000.0],
            "gov.hmrc.energy_profits_levy.rate",
            0.40,
            220_000,
        ),
        # Firm 3: 1m of ring fence profits. 20% instead of 10%: 100,000; x 11.
        (
            "firm_ring_fence_profits",
            [0.0, 0.0, 1_000_000.0],
            "gov.hmrc.corporation_tax.ring_fence.supplementary_charge.rate",
            0.20,
            1_100_000,
        ),
        # The same firm: 35% instead of 30%: 50,000; x 11.
        (
            "firm_ring_fence_profits",
            [0.0, 0.0, 1_000_000.0],
            "gov.hmrc.corporation_tax.ring_fence.main_rate",
            0.35,
            550_000,
        ),
    ],
    ids=["rpdt", "dst", "epl", "supplementary_charge", "ring_fence"],
)
def test_profit_tax_rate_reforms_reach_firm_incidence(
    column, values, parameter, value, expected
):
    data = dataset(
        **{column: values},
        firm_group_digital_services_revenues=[0.0, 600_000_000.0, 0.0],
    )
    _, total, incidence = change_total_and_incidence(data, {parameter: {ALWAYS: value}})
    assert total == pytest.approx([expected, expected], abs=1)
    assert incidence == pytest.approx(expected, abs=1)


def test_transitional_cap_reform_reaches_firm_incidence():
    # Firm 1: 15,500 x 0.499 = 7,734.50 before the revaluation, capped at 5%
    # more, 8,121.225, below 20,000 x 0.442. With no rise allowed the bill is
    # 7,734.50: 386.725 less, for 5 firms.
    data = dataset(
        firm_rateable_value=[20_000.0, 0.0, 0.0],
        firm_rateable_value_march_2026=[15_500.0, 0.0, 0.0],
        firm_region=["WEST_MIDLANDS"] * 3,
    )
    cap = "gov.hmrc.business_rates.transitional_relief.england_2026.cap.small"
    _, total, incidence = change_total_and_incidence(data, {cap: {ALWAYS: 0.0}})
    expected = -5 * 386.725
    np.testing.assert_allclose(total, expected, rtol=1e-4)
    np.testing.assert_allclose(incidence, expected, rtol=1e-4)


@pytest.mark.parametrize(
    "march_2026, supplement, rates",
    [([100_000.0, 0.0, 0.0], 5_000, 245_000), (None, 0, 240_000)],
)
def test_the_march_2026_column_switches_the_supplement_on(
    march_2026, supplement, rates
):
    # Firm 1 (weight 5) has 100,000 now. With its unchanged value on 31 March
    # 2026 it pays 100,000 x 0.48 + 1,000 supplement = 49,000; without the
    # column it is read as new (SI 2026/81 reg 5(2)): 48,000, no supplement.
    columns = {
        "firm_rateable_value": [100_000.0, 0.0, 0.0],
        "firm_region": ["WEST_MIDLANDS"] * 3,
    }
    if march_2026 is not None:
        columns["firm_rateable_value_march_2026"] = march_2026
    simulation = Microsimulation(dataset=dataset(**columns))

    def weighted(variable):
        values = np.asarray(simulation.calculate(variable, YEAR))
        return (values * FIRM_WEIGHTS).sum()

    assert weighted("firm_transitional_relief_supplement") == pytest.approx(
        supplement, abs=1
    )
    assert weighted("firm_business_rates") == pytest.approx(rates, abs=1)


def business_rates(year, reform, **firm):
    simulation = Simulation(
        situation={
            "firms": {
                "firm": {
                    "firm_region": {year: "WEST_MIDLANDS"},
                    **{name: {year: value} for name, value in firm.items()},
                }
            }
        },
        reform=reform,
    )
    return simulation.calculate("firm_business_rates", year)[0]


TRANSITIONAL = "gov.hmrc.business_rates.transitional_relief"


def test_supplement_reform_rolls_forward_each_years_own_rate():
    # 3p from 2027-28 and 1p in 2026-27. The uncapped amount is 60,000 x 0.49
    # x (0.447 + 0.03) / (0.432 + 0.01) = 29,400 x 1.079 = 31,722.60, above
    # the cap: 41,500 x 0.499 x 1.15 x 1.25 x 1.035 = 30,810.365.
    reform = {
        f"{TRANSITIONAL}.england_2026.supplement": {"2027-04-01.2029-03-31": 0.03}
    }
    bill = business_rates(
        2027,
        reform,
        firm_rateable_value=60_000,
        firm_rateable_value_march_2026=41_500,
    )
    assert bill == pytest.approx(30_810.365, abs=0.01)


@pytest.mark.parametrize("nation", ["england", "scotland", "wales"])
@pytest.mark.parametrize("first_year", [2023, 2026])
def test_scheme_is_off_before_its_first_year(nation, first_year):
    region = {"england": "WEST_MIDLANDS"}.get(nation, nation.upper())
    reform = {f"{TRANSITIONAL}.{nation}_{first_year}.first_year": {ALWAYS: 2030}}
    values = {"firm_rateable_value": 60_000, "firm_region": region}
    capped = {f"firm_rateable_value_march_{first_year}": 20_000}
    with_earlier_value = business_rates(first_year, reform, **values, **capped)
    without = business_rates(first_year, None, **values)
    assert with_earlier_value == without
    assert business_rates(first_year, None, **values, **capped) < without


def test_2026_small_business_scheme_follows_a_reform_that_ends_the_2023_one():
    firm = {"firm_rateable_value": 45_000, "firm_rateable_value_march_2026": 40_000}
    both = {**firm, "firm_rateable_value_march_2023": 3_000}
    reform = {f"{TRANSITIONAL}.england_2023.in_effect": {ALWAYS: False}}
    # 1,800 + 800 with the 2023 scheme, 45,000 x 0.442 without it.
    assert business_rates(2026, None, **both) == pytest.approx(2_600, abs=0.01)
    assert business_rates(2026, reform, **both) == pytest.approx(19_890, abs=0.01)


def test_every_firm_input_is_hidden_and_has_an_inert_default():
    """Firm inputs stay out of the household builder (core reads firm as a
    person entity), and each new rule's inputs default to no effect."""
    from policyengine_uk import CountryTaxBenefitSystem

    variables = CountryTaxBenefitSystem().variables
    firm_inputs = [
        variable
        for variable in variables.values()
        if variable.entity.key == "firm"
        and not variable.formulas
        and not variable.adds
        and not variable.subtracts
    ]
    assert firm_inputs
    assert [v.name for v in firm_inputs if not v.hidden_input] == []
    new_inputs = {
        "firm_off_payroll_deemed_payments": 0,
        "firm_off_payroll_deemed_workers": 0,
        "firm_termination_awards": 0,
        "firm_termination_award_recipients": 0,
        "firm_psa_chargeable_earnings": 0,
        "firm_psa_income_tax": 0,
        "firm_group_relief_claimed": 0,
        "firm_group_relief_for_carried_forward_losses_claimed": 0,
        "firm_non_banking_group_relief_claimed": 0,
        "firm_trading_loss_surrendered": 0,
        "firm_input_vat_attributable_to_taxable_supplies": 0,
        "firm_input_vat_attributable_to_exempt_supplies": 0,
        # The de minimis tests are mandatory, so their flag is an opt-out.
        "firm_applies_partial_exemption_de_minimis": True,
        "firm_flat_rate_scheme_continuing_member": False,
        "firm_retail_hospitality_leisure_cap_share": 1,
        "firm_sdil_litres_higher_rate": 0,
        "firm_sdil_litres_lower_rate": 0,
        "firm_plastic_packaging_tonnes_chargeable": 0,
        "firm_relevant_ip_profits": 0,
        "firm_rpd_profits": 0,
        "firm_rpdt_allowance_share": 1,
        "firm_uk_digital_services_revenues": 0,
        "firm_group_uk_digital_services_revenues": 0,
        "firm_group_digital_services_revenues": 0,
        "firm_epl_profits": 0,
        "firm_rd_in_ring_fence_trade": False,
        "firm_ring_fence_profits": 0,
        "firm_ring_fence_profits_supplied": False,
        "firm_ring_fence_financing_costs": 0,
        "firm_ring_fence_investment_expenditure": 0,
        "firm_ring_fence_relevant_income": 0,
        "firm_ring_fence_unactivated_allowance_brought_forward": 0,
        "firm_ring_fence_activated_allowance_brought_forward": 0,
        "firm_ring_fence_losses_brought_forward": 0,
        "firm_ring_fence_losses_brought_forward_financing_costs": 0,
        "firm_claims_ring_fence_loss_against_other_profits": False,
        "firm_ring_fence_losses_claimed_against_other_profits": 0,
        "firm_claims_ring_fence_expenditure_supplement": False,
        "firm_ring_fence_supplement_periods_claimed": 0,
        "firm_ring_fence_supplement_pool_brought_forward": 0,
        "firm_ring_fence_supplement_pool_reductions": 0,
        # An even spread over the year, not an inert value: it matters only
        # where there is new main-rate spend.
        "firm_main_rate_first_year_allowance_share_from_1_january": 90 / 365,
        "firm_aia_transition_restricted_share": 0,
        "firm_sba_first_year_use_share": 1,
        "firm_largest_property_rateable_value": 0,
        "firm_second_largest_property_rateable_value": 0,
        "firm_n_local_authorities": 1,
        "firm_rateable_value_march_2023": 0,
        "firm_rateable_value_march_2026": 0,
        "firm_connected_companies_rd_expenditure": 0,
        "firm_connected_companies_total_relevant_expenditure": 0,
    }
    for name, default in new_inputs.items():
        assert variables[name].default_value == default, name
    district = variables["firm_northern_ireland_district"]
    assert district.default_value.name == "UNKNOWN"


@pytest.mark.parametrize(
    "year, proceeds, expected_tax",
    [
        # Profit 1,000,000 plus the charge of 100,000, less 18% x 1,000,000:
        # 25% x 920,000.
        (2025, 100_000, 230_000),
        # Profit 2,000,000 - 14% x 600,000 + 500,000: 25% x 2,416,000.
        (2026, 500_000, 604_000),
    ],
)
def test_ending_full_expensing_keeps_the_charge_on_plant_already_expensed(
    year, proceeds, expected_tax
):
    # The plant was fully expensed in an earlier year, so ending the
    # allowance for new spending leaves the section 59A charge in place.
    profit, pool = (1_000_000, 1_000_000) if year == 2025 else (2_000_000, 600_000)
    simulation = Simulation(
        situation={
            "firms": {
                "firm": {
                    "firm_legal_form": {year: "COMPANY"},
                    "firm_taxable_trading_profit": {year: profit},
                    "firm_main_pool_brought_forward": {year: pool},
                    "firm_disposal_proceeds_main_pool": {year: proceeds},
                    "firm_disposal_proceeds_full_expensing": {year: proceeds},
                }
            }
        },
        reform={
            "gov.hmrc.corporation_tax.capital_allowances.first_year_allowances"
            ".full_expensing_rate": {str(year): 0}
        },
    )
    for scenario in (simulation.baseline, simulation):
        assert scenario.calculate("firm_full_expensing_balancing_charge", year) == [
            proceeds
        ]
        assert scenario.calculate("corporation_tax", year)[0] == pytest.approx(
            expected_tax, abs=1
        )


def test_a_first_year_allowance_reform_keeps_its_dates():
    # 2,000,000 of plant for leasing in 2025-26, half of it from January.
    # The AIA covers the half bought by December. A 60% rate from 1 January
    # to 5 April 2026 then gives 60% x 1,000,000 in 2025-26, and the reform of
    # 2026-27 does not reach back to it.
    path = "gov.hmrc.corporation_tax.capital_allowances.first_year_allowances.main_rate"
    situation = {
        "firms": {
            "firm": {
                "firm_legal_form": {2025: "COMPANY"},
                "firm_capex_main_pool_new_for_leasing": {2025: 2_000_000},
                "firm_main_rate_first_year_allowance_share_from_1_january": {2025: 0.5},
            }
        }
    }
    for reform, expected in (
        ({path: {"2026-01-01.2026-04-05": 0.6}}, 600_000),
        ({path: {"2026": 0.6}}, 400_000),
        # A bare 2025 runs to 5 April 2026, over both parts of the year: the
        # AIA and the first-year allowance then take 1,000,000 each.
        ({path: {"2025": 0.6}}, 600_000),
    ):
        simulation = Simulation(situation=situation, reform=reform)
        assert simulation.calculate("firm_main_rate_first_year_allowance", 2025)[
            0
        ] == pytest.approx(expected, abs=0.1)


def prior_year_firms(**firms) -> dict:
    """A situation of firms: 100 workers on a paybill of 1.6 million in
    2024-25, with each firm's own inputs on top. A firm that leaves out an
    input another firm gives for a year gives None (null) for it, so it does
    not supply it: the formula runs for it, or without one it takes the
    default and counts as not supplied (``supplied_for_firms``)."""
    situation = {
        name: {"firm_paybill": {2024: 1_600_000}, "firm_employees": {2024: 100}}
        | inputs
        for name, inputs in firms.items()
    }
    variables = {variable for inputs in situation.values() for variable in inputs}
    for variable in variables:
        years = {
            year for inputs in situation.values() for year in inputs.get(variable, {})
        }
        for inputs in situation.values():
            given = inputs.get(variable, {})
            inputs[variable] = dict.fromkeys(years - set(given)) | given
    return {"firms": situation}


PRIOR_YEAR_PAYROLL = {
    "firm_paybill": {2023: 1_600_000, 2024: 1_600_000},
    "firm_employees": {2023: 100, 2024: 100},
}
SECONDARY_SCALE = "gov.hmrc.national_insurance.class_1.employer_scale[1]"
NON_APPRENTICE_WAGE = "gov.hmrc.minimum_wage.non_apprentice"


@pytest.mark.parametrize("inputs", [PRIOR_YEAR_PAYROLL, {}], ids=["payroll", "none"])
def test_a_rate_rise_this_year_keeps_the_employment_allowance(inputs):
    # 2023-24: 13.8% x (1,600,000 - 100 x 9,100) = 95,220, under 100,000. A
    # 15% rate in 2024-25 alone charges 103,500, less the 5,000 allowance.
    simulation = Simulation(
        situation=prior_year_firms(firm=inputs),
        reform={f"{SECONDARY_SCALE}.rate": {"2024": 0.15}},
    )

    def value(variable):
        return simulation.calculate(variable, 2024)[0]

    prior = value("firm_prior_year_secondary_class_1_liabilities")
    assert prior == pytest.approx(95_220, abs=0.1)
    assert value("firm_employer_ni_before_allowance") == pytest.approx(103_500, abs=0.1)
    assert value("firm_employer_ni") == pytest.approx(98_500, abs=0.1)
    assert value("firm_prior_year_liabilities_estimated") == (not inputs)


def test_each_firm_uses_the_best_prior_year_data_it_gives():
    # The first gives the liabilities, the second last year's payroll (a
    # paybill of 1,000,000: 13.8% x 90,000 = 12,420), the third this year's
    # earnings above the threshold (13.8% x 800,000 = 110,400) and the last
    # only this year's payroll (95,220).
    simulation = Simulation(
        situation=prior_year_firms(
            liabilities={
                "firm_prior_year_secondary_class_1_liabilities": {2024: 120_000}
            },
            payroll={
                "firm_paybill": {2023: 1_000_000, 2024: 1_600_000},
                "firm_employees": {2023: 100, 2024: 100},
            },
            earnings={
                "firm_class_1_earnings_above_secondary_threshold": {2024: 800_000}
            },
            neither={},
        )
    )
    prior = simulation.calculate("firm_prior_year_secondary_class_1_liabilities", 2024)
    assert prior == pytest.approx([120_000, 12_420, 110_400, 95_220], abs=0.1)
    estimated = simulation.calculate("firm_prior_year_liabilities_estimated", 2024)
    assert estimated.tolist() == [False, False, True, True]
    allowance = simulation.calculate("employment_allowance", 2024)
    assert allowance == pytest.approx([0, 5_000, 0, 5_000])


def test_supplied_gross_contributions_count_in_the_prior_year_test():
    """A firm can give its secondary contributions in place of a payroll. At
    100,000 or more the year before it cannot claim the allowance (National
    Insurance Contributions Act 2014 s.2(4B))."""
    gross = "firm_employer_ni_before_allowance"
    simulation = Simulation(
        situation={
            "firms": {
                "both_years": {gross: {2023: 120_000, 2024: 90_000}},
                "this_year": {gross: {2023: 0, 2024: 120_000}},
                "small": {gross: {2023: 80_000, 2024: 120_000}},
            }
        }
    )
    prior = "firm_prior_year_secondary_class_1_liabilities"
    estimated = "firm_prior_year_liabilities_estimated"
    assert simulation.calculate(prior, 2024).tolist() == [120_000, 0, 80_000]
    assert simulation.calculate(estimated, 2024).tolist() == [False] * 3
    assert simulation.calculate("firm_employer_ni", 2024).tolist() == [
        90_000,
        115_000,
        115_000,
    ]


def test_this_years_supplied_contributions_estimate_last_years():
    """They rank above the paybill and headcount, which approximate them
    (95,220), and below supplied earnings above the threshold, which take
    last year's own rate: 13.8% x 800,000 = 110,400. A rate reform of this
    year moves none of the three."""
    gross = {"firm_employer_ni_before_allowance": {2024: 120_000}}
    earnings = {"firm_class_1_earnings_above_secondary_threshold": {2024: 800_000}}
    situation = prior_year_firms(payroll=gross, earnings=gross | earnings)
    situation["firms"]["alone"] = gross | {
        "firm_class_1_earnings_above_secondary_threshold": {2024: None}
    }
    for reform in (None, {f"{SECONDARY_SCALE}.rate": {"2024": 0.2}}):
        simulation = Simulation(situation=situation, reform=reform)
        assert simulation.calculate(
            "firm_prior_year_secondary_class_1_liabilities", 2024
        ) == pytest.approx([120_000, 110_400, 120_000], abs=0.1)
        assert (
            simulation.calculate("firm_prior_year_liabilities_estimated", 2024).tolist()
            == [True] * 3
        )
        assert simulation.calculate("firm_employer_ni", 2024).tolist() == [120_000] * 3


@pytest.mark.parametrize("years", [[2023], [2022, 2023]], ids=["estimate", "payroll"])
def test_the_2023_24_limit_takes_2022_23_at_its_30_april_rate(years):
    # 15.05% x (1,585,000 - 100 x 9,100) = 101,587.50, over the limit. The
    # rate fell to 13.8% on 6 November 2022, so level pay gave about 98,000:
    # a firm this close to the limit needs to supply its liabilities.
    inputs = {
        "firm_paybill": {year: 1_585_000 for year in years},
        "firm_employees": {year: 100 for year in years},
    }
    prior = "firm_prior_year_secondary_class_1_liabilities"
    simulation = Simulation(situation={"firms": {"firm": inputs}})
    assert simulation.calculate(prior, 2023)[0] == pytest.approx(101_587.5, abs=0.1)
    assert simulation.calculate("employment_allowance", 2023)[0] == 0
    simulation = Simulation(
        situation={"firms": {"firm": inputs | {prior: {2023: 98_070}}}}
    )
    assert simulation.calculate("employment_allowance", 2023)[0] == 5_000


@pytest.mark.parametrize(
    "path, value, gross",
    [
        # 20,000 hours paid 200,000 need 28,800 more at 11.44 an hour. Weekly
        # threshold of 100: 13.8% x (1,628,800 - 100 x 5,200).
        (f"{SECONDARY_SCALE}.threshold", 100, 153_014.4),
        # At 20 an hour they need 200,000 more: 13.8% x (1,800,000 - 910,000).
        (f"{NON_APPRENTICE_WAGE}[4].amount", 20, 122_820),
    ],
    ids=["threshold", "minimum_wage"],
)
def test_other_changes_this_year_leave_the_prior_year_estimate_alone(
    path, value, gross
):
    simulation = Simulation(
        situation=prior_year_firms(
            firm={
                "firm_low_paid_hours": {2024: 20_000},
                "firm_low_paid_paybill": {2024: 200_000},
            }
        ),
        reform={path: {"2024": value}},
    )
    for scenario in (simulation.baseline, simulation):
        prior = scenario.calculate(
            "firm_prior_year_secondary_class_1_liabilities", 2024
        )
        # At 10.42 an hour in 2023-24 they need 8,400 more: 13.8% x
        # (1,608,400 - 910,000).
        assert prior[0] == pytest.approx(96_379.2, abs=0.1)
        assert scenario.calculate("employment_allowance", 2024)[0] == 5_000
    assert simulation.calculate("firm_employer_ni_before_allowance", 2024)[
        0
    ] == pytest.approx(gross, abs=0.1)


def test_the_prior_year_estimate_flag_follows_the_limit_and_the_data():
    # No limit in 2019-20 or 2025-26. 2020-21 has last year's payroll;
    # 2021-22 does not.
    simulation = Simulation(
        situation={
            "firms": {
                "firm": {
                    "firm_paybill": {2019: 1_600_000},
                    "firm_employees": {2019: 100},
                }
            }
        }
    )
    for year, expected in ((2019, False), (2020, False), (2021, True), (2025, False)):
        estimated = simulation.calculate("firm_prior_year_liabilities_estimated", year)
        assert estimated.tolist() == [expected], year


def test_a_rate_rise_last_year_too_moves_the_prior_year_test():
    # 15% in both years: 2023-24 liabilities are 15% x 690,000 = 103,500, over
    # the limit, so the firm pays all 103,500 in 2024-25 with no
    # allowance.
    simulation = Simulation(
        situation=prior_year_firms(firm=PRIOR_YEAR_PAYROLL),
        reform={f"{SECONDARY_SCALE}.rate": {"2023": 0.15, "2024": 0.15}},
    )
    prior = simulation.calculate("firm_prior_year_secondary_class_1_liabilities", 2024)
    assert prior[0] == pytest.approx(103_500, abs=0.1)
    assert simulation.calculate("employment_allowance", 2024)[0] == 0
    assert simulation.baseline.calculate("employment_allowance", 2024)[0] == 5_000
