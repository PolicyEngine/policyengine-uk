"""Firm tax aggregates and their household incidence.

``firm_tax`` and ``firm_only_tax`` are firm liabilities. ``firm_tax_change_total``
is the firm_weight-weighted change in ``firm_only_tax`` between a reform and
its baseline, less the change in the Employment Allowance, and ``firm_tax_incidence`` spreads it over households. Both are
0 in a household situation and without a baseline, and are not yet terms of
any household tax.
"""

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data import UKSingleYearDataset

YEAR = 2026
# Raise the corporation tax main rate from 25% to 30%.
CT_REFORM = {"gov.hmrc.corporation_tax.main_rate": {"2020-01-01.2035-12-31": 0.3}}

# 2026-27 values: employer Class 1 15% above 96.153846 a week x 52 (about
# 5,000 a year per employee); Employment Allowance 10,500; corporation tax 25%
# main and 19% small profits, marginal relief 3/200 between 50,000 and 250,000;
# business rates 43.2p small and 48p standard multipliers, small business rate
# relief in full up to a rateable value of 12,000; VAT 20%, registration above
# 90,000 of taxable turnover.
FIRMS = {
    # A single-director company: no Employment Allowance.
    "consultancy": {
        "firm_is_single_director_company": True,
        "firm_employees": 1,
        "firm_paybill": 60_000,
        "firm_taxable_trading_profit": 45_000,
    },
    # A sole trader: no corporation tax, and under the VAT threshold.
    "shop": {
        "firm_legal_form": "SOLE_TRADER",
        "firm_employees": 2,
        "firm_paybill": 50_000,
        "firm_taxable_trading_profit": 70_000,
        "firm_rateable_value": 10_000,
        "firm_standard_rated_supplies": 85_000,
    },
    # A company with exempt distributions, which raise its augmented profits
    # and so cut its marginal relief.
    "manufacturer": {
        "firm_employees": 10,
        "firm_paybill": 400_000,
        "firm_taxable_trading_profit": 100_000,
        "firm_exempt_distributions": 100_000,
        "firm_rateable_value": 60_000,
        "firm_standard_rated_supplies": 500_000,
        "firm_input_vat": 40_000,
    },
}

EXPECTED = {
    # Consultancy: 19% x 45,000 = 8,550 (augmented profits under 50,000).
    # Shop: a sole trader pays none.
    # Manufacturer: augmented 100,000 + 100,000 = 200,000, in the band;
    # relief 3/200 x (250,000 - 200,000) x 100,000/200,000 = 375;
    # 25% x 100,000 - 375 = 24,625.
    "corporation_tax": [8_550, 0, 24_625],
    # Consultancy: excluded as a single-director company.
    # Shop: min(10,500, (50,000 - 2 x 5,000) x 15% = 6,000) = 6,000.
    # Manufacturer: min(10,500, (400,000 - 10 x 5,000) x 15% = 52,500).
    "employment_allowance": [0, 6_000, 10_500],
    # (60,000 - 5,000) x 15% = 8,250; 6,000 - 6,000 = 0; 52,500 - 10,500.
    "firm_employer_ni": [8_250, 0, 42_000],
    # 0.5% of each paybill is under the 15,000 allowance.
    "apprenticeship_levy": [0, 0, 0],
    # Consultancy: no property. Shop: 10,000 x 43.2p = 4,320, all relieved by
    # small business rate relief. Manufacturer: 60,000 x 48p = 28,800.
    "firm_business_rates": [0, 0, 28_800],
    # Shop: 85,000 is under the threshold. Manufacturer: 20% x 500,000
    # - 40,000 = 60,000.
    "firm_vat": [0, 0, 60_000],
    # Sums of the above (bank surcharge 0):
    # 8,550 + 8,250 = 16,800; 0; 24,625 + 42,000 + 28,800 + 60,000 = 155,425.
    "firm_tax": [16_800, 0, 155_425],
    # Corporation tax + apprenticeship levy + business rates (the Employment
    # Allowance moves with employer NI and is left out): 8,550; 0;
    # 24,625 + 28,800 = 53,425.
    "firm_only_tax": [8_550, 0, 53_425],
}

HOUSEHOLD = {
    "people": {"adult": {"age": 40, "employment_income": 40_000}},
    "benunits": {"benunit": {"members": ["adult"]}},
    "households": {"household": {"members": ["adult"], "corporate_sector_wealth": 1e6}},
}


@pytest.fixture(scope="module")
def firms_only():
    return Simulation(situation={"firms": FIRMS})


@pytest.mark.parametrize("variable", sorted(EXPECTED))
def test_firms_only_situation_hand_computed(firms_only, variable):
    assert firms_only.populations["person"].count == 0
    assert firms_only.calculate(variable, YEAR) == pytest.approx(
        EXPECTED[variable], abs=1
    )


@pytest.mark.parametrize(
    "situation",
    [HOUSEHOLD, {**HOUSEHOLD, "firms": FIRMS}],
    ids=["household", "household_and_firms"],
)
@pytest.mark.parametrize("reform", [None, CT_REFORM], ids=["no_reform", "reform"])
def test_incidence_is_zero_in_a_situation(situation, reform):
    """A situation is not data, so even with firms and a reform that changes
    their liability the aggregate and its incidence are 0. (Without a reform
    the UK simulation's baseline is a clone of itself.)"""
    simulation = Simulation(situation=situation, reform=reform)
    assert simulation.calculate("firm_tax_change_total", YEAR).tolist() == [0]
    assert simulation.calculate("firm_tax_incidence", YEAR).tolist() == [0]


def test_a_situation_reform_still_changes_firm_liability():
    """The zero above is not because the reform misses firms."""
    simulation = Simulation(situation={**HOUSEHOLD, "firms": FIRMS}, reform=CT_REFORM)
    change = simulation.calculate(
        "corporation_tax", YEAR
    ) - simulation.baseline.calculate("corporation_tax", YEAR)
    # Only the manufacturer, in the marginal relief band, pays the main rate:
    # 5% x 100,000 = 5,000 more; marginal relief does not depend on it.
    assert change == pytest.approx([0, 0, 5_000], abs=0.01)


HOUSEHOLD_WEIGHTS = [100.0, 200.0]
FIRM_WEIGHTS = [5.0, 7.0, 11.0]
# Firm profits: above the upper limit, in the marginal relief band, and under
# the lower limit.
FIRM_PROFITS = [1_000_000.0, 100_000.0, 40_000.0]


def dataset(year: int = YEAR) -> UKSingleYearDataset:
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
                # Weighted total 100 x 100,000 + 200 x 200,000 = 50,000,000,
                # so shareholdings are 0.002 and 0.004 and sum (weighted) to 1.
                "corporate_sector_wealth": [100_000.0, 200_000.0],
            }
        ),
        firm=pd.DataFrame(
            {
                "firm_id": [1, 2, 3],
                "firm_weight": FIRM_WEIGHTS,
                "firm_taxable_trading_profit": FIRM_PROFITS,
                "firm_paybill": [2_000_000.0, 300_000.0, 0.0],
                "firm_employees": [40.0, 8.0, 0.0],
                "firm_rateable_value": [150_000.0, 20_000.0, 0.0],
            }
        ),
        fiscal_year=year,
    )


@pytest.fixture(scope="module")
def reformed():
    return Microsimulation(dataset=dataset(), reform=CT_REFORM)


def test_dataset_change_total_is_the_weighted_firm_only_tax_change(reformed):
    # Per firm, the 5-point rise in the main rate adds 5% x 1,000,000 =
    # 50,000; 5% x 100,000 = 5,000 (marginal relief unchanged); and 0 under
    # the small profits rate. Nothing else in firm_only_tax moves.
    per_firm = np.asarray(reformed.calculate("firm_only_tax", YEAR)) - np.asarray(
        reformed.baseline.calculate("firm_only_tax", YEAR)
    )
    assert per_firm == pytest.approx([50_000, 5_000, 0], abs=0.01)
    # Weighted: 5 x 50,000 + 7 x 5,000 + 11 x 0 = 285,000.
    total = np.asarray(reformed.calculate("firm_tax_change_total", YEAR))
    assert total == pytest.approx([285_000, 285_000], abs=0.01)


def test_dataset_incidence_sums_to_the_change_total(reformed):
    shareholding = np.asarray(reformed.calculate("shareholding", YEAR))
    assert shareholding == pytest.approx([0.002, 0.004])
    incidence = np.asarray(reformed.calculate("firm_tax_incidence", YEAR))
    # Capital incidence 1: 285,000 x 0.002 = 570 and 285,000 x 0.004 = 1,140.
    assert incidence == pytest.approx([570, 1_140])
    # 100 x 570 + 200 x 1,140 = 285,000.
    assert (incidence * HOUSEHOLD_WEIGHTS).sum() == pytest.approx(285_000)


def test_dataset_labour_incidence_sums_to_the_change_total():
    """With all of the change on workers, each household bears its share of
    weighted employment income: 100 x 20,000 + 200 x 60,000 = 14,000,000, so
    shares of 1/700 and 3/700 of 285,000."""
    simulation = Microsimulation(
        dataset=dataset(),
        reform={
            **CT_REFORM,
            "gov.contrib.policyengine.firm_incidence.capital": {
                "2020-01-01.2035-12-31": 0
            },
            "gov.contrib.policyengine.firm_incidence.labour": {
                "2020-01-01.2035-12-31": 1
            },
        },
    )
    incidence = np.asarray(simulation.calculate("firm_tax_incidence", YEAR))
    assert incidence == pytest.approx([285_000 / 700, 3 * 285_000 / 700])
    assert (incidence * HOUSEHOLD_WEIGHTS).sum() == pytest.approx(285_000)


LABOUR_REFORM = {
    **CT_REFORM,
    "gov.contrib.policyengine.firm_incidence.capital": {"2020-01-01.2035-12-31": 0},
    "gov.contrib.policyengine.firm_incidence.labour": {"2020-01-01.2035-12-31": 1},
}


def test_part_of_the_uk_carrying_uk_employment_income_keeps_its_labour_share():
    """The second household alone, taken from data that carries the UK total
    of employment income (14,000,000), still bears 3/700 of the 285,000
    change; without the total it would take all of it: 285,000 / 200 =
    1,425 per household."""
    from policyengine_uk.utils.uk_totals import EMPLOYMENT_INCOME_TOTAL, add_uk_totals

    carrying = add_uk_totals(dataset())
    assert carrying.household[EMPLOYMENT_INCOME_TOTAL].tolist() == [14_000_000] * 2
    part = carrying.copy()
    part.household = part.household[part.household.household_id == 2]
    part.person = part.person[part.person.person_household_id == 2]
    part.benunit = part.benunit[part.benunit.benunit_id == 2]
    incidence = Microsimulation(dataset=part, reform=LABOUR_REFORM).calculate(
        "firm_tax_incidence", YEAR
    )
    assert np.asarray(incidence) == pytest.approx([3 * 285_000 / 700])
    uncarried = part.copy()
    uncarried.household = uncarried.household.drop(columns=EMPLOYMENT_INCOME_TOTAL)
    incidence = Microsimulation(dataset=uncarried, reform=LABOUR_REFORM).calculate(
        "firm_tax_incidence", YEAR
    )
    assert np.asarray(incidence) == pytest.approx([285_000 / 200])


def test_dataset_without_a_reform_has_no_change():
    """A UK simulation built without a reform has a clone of itself as its
    baseline, so the change is 0."""
    simulation = Microsimulation(dataset=dataset())
    for variable in ("firm_tax_change_total", "firm_tax_incidence"):
        assert np.asarray(simulation.calculate(variable, YEAR)).tolist() == [0, 0]


def test_dataset_with_no_baseline_has_no_change():
    """A UK simulation always has a baseline (its baseline's is a clone of
    it), so take it away to reach the no-baseline branch: the change is 0,
    though the firms are taxed."""
    simulation = Microsimulation(dataset=dataset(), reform=CT_REFORM)
    simulation.baseline = None
    assert np.asarray(simulation.calculate("firm_only_tax", YEAR)).sum() > 0
    for variable in ("firm_tax_change_total", "firm_tax_incidence"):
        assert np.asarray(simulation.calculate(variable, YEAR)).tolist() == [0, 0]


def test_dataset_incidence_leaves_household_tax_unchanged(reformed):
    """Not yet wired in: a corporation tax reform leaves household_tax alone."""
    assert np.array_equal(
        np.asarray(reformed.calculate("household_tax", YEAR)),
        np.asarray(reformed.baseline.calculate("household_tax", YEAR)),
    )


def small_payroll_dataset() -> UKSingleYearDataset:
    """The dataset above with the second firm's employer NI under the
    Employment Allowance: (60,000 - 8 x 5,000) x 15% = 3,000."""
    data = dataset()
    data.firm.loc[1, "firm_paybill"] = 60_000.0
    return data


EMPLOYER_NI_REFORM = {
    "gov.hmrc.national_insurance.class_1.employer_scale[1].rate": {
        "2020-01-01.2035-12-31": 0.2
    }
}


def test_employer_ni_rate_rise_nets_out_for_a_firm_under_the_allowance():
    """Household ni_employer counts the gross change in employer NI, so the
    firm-only total subtracts the full change in the Employment Allowance.
    A 15% to 20% rate rise takes the second firm's liability from 3,000 to
    4,000, still under the 10,500 allowance: its allowance rises by 1,000 and
    it pays nothing either way. Weighted: -7 x 1,000 = -7,000, which offsets
    the 7,000 of extra gross employer NI on the household side."""
    simulation = Microsimulation(
        dataset=small_payroll_dataset(), reform=EMPLOYER_NI_REFORM
    )

    def change(variable):
        return np.asarray(simulation.calculate(variable, YEAR)) - np.asarray(
            simulation.baseline.calculate(variable, YEAR)
        )

    allowance_change = change("employment_allowance")
    assert allowance_change == pytest.approx([0, 1_000, 0], abs=0.01)
    # For every firm, the gross change less the allowance change is the
    # change in what it pays.
    assert change("firm_employer_ni_before_allowance") - allowance_change == (
        pytest.approx(change("firm_employer_ni"), abs=0.01)
    )
    assert change("firm_employer_ni")[1] == pytest.approx(0, abs=0.01)
    total = np.asarray(simulation.calculate("firm_tax_change_total", YEAR))
    assert total == pytest.approx([-7_000, -7_000], abs=0.01)
    # Capital incidence by shareholding 0.002 and 0.004.
    incidence = np.asarray(simulation.calculate("firm_tax_incidence", YEAR))
    assert incidence == pytest.approx([-14, -28], abs=0.01)


def test_april_2025_package_nets_out_for_a_firm_under_the_allowance():
    """The April 2025 employer NI package on a 2024-25 firm: rate 13.8% to
    15%, secondary threshold 9,100 to 5,000 a year, allowance 5,000 to
    10,500. Four employees on a 60,000 paybill: gross liability
    (60,000 - 4 x 9,100) x 13.8% = 3,256.80 becomes
    (60,000 - 4 x 5,000) x 15% = 6,000. Both are under the allowance, so
    the firm pays nothing either way. The household side counts the gross
    rise of 2,743.20; the firm-only total subtracts the same rise in the
    allowance: -7 x 2,743.20 = -19,202.40. The package also removed the
    100,000 prior-year limit; that is not reformed here, since the firm is
    far below it."""
    data = dataset(2024)
    data.firm = data.firm.iloc[1:2].copy()
    data.firm["firm_paybill"] = 60_000.0
    data.firm["firm_employees"] = 4.0
    data.firm["firm_taxable_trading_profit"] = 0.0
    data.firm["firm_rateable_value"] = 0.0
    simulation = Microsimulation(
        dataset=data,
        reform={
            "gov.hmrc.national_insurance.class_1.employer_scale[1].rate": {
                "2020-01-01.2035-12-31": 0.15
            },
            "gov.hmrc.national_insurance.class_1.employer_scale[1].threshold": {
                "2020-01-01.2035-12-31": 5_000 / 52
            },
            "gov.hmrc.national_insurance.employment_allowance.amount": {
                "2020-01-01.2035-12-31": 10_500
            },
        },
    )

    def both(variable):
        return (
            np.asarray(simulation.baseline.calculate(variable, 2024)),
            np.asarray(simulation.calculate(variable, 2024)),
        )

    gross_before, gross_after = both("firm_employer_ni_before_allowance")
    assert gross_before == pytest.approx([3_256.80], abs=0.01)
    assert gross_after == pytest.approx([6_000], abs=0.01)
    allowance_before, allowance_after = both("employment_allowance")
    assert allowance_before == pytest.approx(gross_before, abs=0.01)
    assert allowance_after == pytest.approx(gross_after, abs=0.01)
    paid_before, paid_after = both("firm_employer_ni")
    assert paid_before == pytest.approx([0], abs=0.01)
    assert paid_after == pytest.approx([0], abs=0.01)
    total = np.asarray(simulation.calculate("firm_tax_change_total", 2024))
    assert total == pytest.approx([-19_202.40, -19_202.40], abs=0.01)


def test_employment_allowance_reform_reaches_firm_incidence():
    """Cutting the allowance to 5,000 at baseline liabilities: the first firm
    (liability 270,000) loses 5,500, the second (liability 3,000) keeps
    3,000, the third has none. Weighted: 5 x 5,500 = 27,500 more tax."""
    simulation = Microsimulation(
        dataset=small_payroll_dataset(),
        reform={
            "gov.hmrc.national_insurance.employment_allowance.amount": {
                "2020-01-01.2035-12-31": 5_000
            }
        },
    )
    total = np.asarray(simulation.calculate("firm_tax_change_total", YEAR))
    assert total == pytest.approx([27_500, 27_500], abs=0.01)


def prior_year_limit_dataset() -> UKSingleYearDataset:
    """One 2024-25 firm (weight 5) with about 90,000 of secondary Class 1
    liabilities: 13.8% above 9,100 a year, one employee paid
    9,100 + 90,000 / 0.138 = 661,275."""
    data = dataset(2024)
    data.firm = data.firm.iloc[:1].copy()
    data.firm["firm_paybill"] = 9_100 + 90_000 / 0.138
    data.firm["firm_employees"] = 1.0
    data.firm["firm_taxable_trading_profit"] = 0.0
    data.firm["firm_rateable_value"] = 0.0
    return data


def test_employer_ni_rate_rise_past_the_prior_year_limit_counts_the_lost_allowance():
    """In 2024-25 a firm whose prior-year secondary liabilities reach
    100,000 loses the allowance. With no prior-year data they are estimated
    from this year's payroll at last year's rules. The reform covers 2023-24,
    so it lifts the estimate from about 90,000 to about 130,000 and takes the
    5,000 allowance away. Household ni_employer counts only the gross rise,
    so the firm-only total counts the lost allowance: 5 x 5,000 = 25,000."""
    simulation = Microsimulation(
        dataset=prior_year_limit_dataset(), reform=EMPLOYER_NI_REFORM
    )
    baseline_eligible = simulation.baseline.calculate(
        "employment_allowance_eligible", 2024
    )
    reform_eligible = simulation.calculate("employment_allowance_eligible", 2024)
    assert np.asarray(baseline_eligible).tolist() == [True]
    assert np.asarray(reform_eligible).tolist() == [False]
    total = np.asarray(simulation.calculate("firm_tax_change_total", 2024))
    assert total == pytest.approx([25_000, 25_000], abs=0.01)


def test_a_rate_rise_this_year_leaves_the_estimated_prior_year_limit_alone():
    """The same firm and rate, but from 6 April 2024 only: 2023-24
    liabilities stay at about 90,000, so the firm keeps its allowance in both
    simulations and the firm-only total does not move."""
    simulation = Microsimulation(
        dataset=prior_year_limit_dataset(),
        reform={
            "gov.hmrc.national_insurance.class_1.employer_scale[1].rate": {"2024": 0.2}
        },
    )
    for scenario in (simulation.baseline, simulation):
        assert np.asarray(
            scenario.calculate("employment_allowance", 2024)
        ) == pytest.approx([5_000])
        assert np.asarray(
            scenario.calculate("firm_prior_year_liabilities_estimated", 2024)
        ).tolist() == [True]
    total = np.asarray(simulation.calculate("firm_tax_change_total", 2024))
    assert total == pytest.approx([0, 0], abs=0.01)


def test_supplied_prior_year_liabilities_keep_the_allowance_through_a_rate_rise():
    """Supplied prior-year liabilities of 90,000 are the same in both
    simulations, so the firm keeps its 5,000 allowance (its liability is
    above 5,000 either way) and the firm-only total does not move."""
    data = prior_year_limit_dataset()
    data.firm["firm_prior_year_secondary_class_1_liabilities"] = 90_000.0
    simulation = Microsimulation(dataset=data, reform=EMPLOYER_NI_REFORM)
    assert np.asarray(
        simulation.calculate("employment_allowance", 2024)
    ) == pytest.approx([5_000])
    total = np.asarray(simulation.calculate("firm_tax_change_total", 2024))
    assert total == pytest.approx([0, 0], abs=0.01)


def test_dataset_with_a_firmless_baseline_raises():
    """The baseline must carry the same firm table; one built without firms
    cannot be compared firm by firm."""
    data = dataset()
    firmless = UKSingleYearDataset(
        person=data.person,
        benunit=data.benunit,
        household=data.household,
        fiscal_year=YEAR,
    )
    simulation = Microsimulation(dataset=dataset(), reform=CT_REFORM)
    simulation.baseline = Microsimulation(dataset=firmless)
    with pytest.raises(ValueError, match="different number of firms"):
        simulation.calculate("firm_tax_change_total", YEAR)


@pytest.mark.parametrize("year", [2025, 2024])
def test_employment_allowance_eligibility_exclusions(year):
    """A charity public body (eligible), a non-charity public body
    (excluded), a single-director company (excluded), a non-claimant group
    member (excluded), and two ordinary firms with prior-year liabilities
    over and under 100,000 (the over one excluded in 2024-25 only)."""
    data = dataset(year)
    data.firm = pd.DataFrame(
        {
            "firm_id": [1, 2, 3, 4, 5, 6],
            "firm_weight": [2.0, 3.0, 5.0, 7.0, 11.0, 13.0],
            "firm_paybill": [300_000.0] * 6,
            "firm_employees": [8.0] * 6,
            "firm_is_public_body": [True, True, False, False, False, False],
            "firm_is_charity": [True, False, False, False, False, False],
            "firm_is_single_director_company": [False, False, True] + [False] * 3,
            "firm_claims_employment_allowance": [True] * 3 + [False] + [True] * 2,
            "firm_prior_year_secondary_class_1_liabilities": [
                0.0,
                0.0,
                0.0,
                0.0,
                150_000.0,
                50_000.0,
            ],
        }
    )
    simulation = Microsimulation(dataset=data)
    eligible = np.asarray(simulation.calculate("employment_allowance_eligible", year))
    if year == 2024:
        assert eligible.tolist() == [True, False, False, False, False, True]
    else:
        assert eligible.tolist() == [True, False, False, False, True, True]


# Firm-only parameter reforms on the dataset above. 2026-27 baseline: standard
# multiplier 48p (rateable value 51,000 to 499,999); apprenticeship levy 0.5%
# of the paybill less a 15,000 allowance; corporation tax main rate 25%.
# Firms: profits 1,000,000 / 100,000 / 40,000; paybills 2,000,000 / 300,000 /
# 0; rateable values 150,000 / 20,000 / 0; weights 5 / 7 / 11.
FIRM_ONLY_REFORMS = {
    # Only the first firm pays the standard multiplier (20,000 is under the
    # 51,000 small business threshold): 150,000 x 2p = 3,000; 5 x 3,000.
    "business_rates_standard_multiplier": (
        "gov.hmrc.business_rates.multipliers.standard",
        0.50,
        15_000,
    ),
    # Baseline 0.5% x 2,000,000 = 10,000 and 1,500 are under the allowance.
    # At 1%: 20,000 - 15,000 = 5,000 for the first firm; 3,000 is still
    # under it. 5 x 5,000 = 25,000.
    "apprenticeship_levy_rate": (
        "gov.hmrc.apprenticeship_levy.rate",
        0.01,
        25_000,
    ),
    # With no allowance: 10,000 and 1,500. 5 x 10,000 + 7 x 1,500 = 60,500.
    "apprenticeship_levy_allowance": (
        "gov.hmrc.apprenticeship_levy.allowance",
        0,
        60_500,
    ),
    # 1% x 1,000,000 = 10,000; 1% x 100,000 = 1,000 (marginal relief does not
    # depend on the main rate); 0 under the lower limit.
    # 5 x 10,000 + 7 x 1,000 = 57,000.
    "corporation_tax_main_rate": (
        "gov.hmrc.corporation_tax.main_rate",
        0.26,
        57_000,
    ),
}


@pytest.mark.parametrize(
    "parameter, value, expected",
    list(FIRM_ONLY_REFORMS.values()),
    ids=list(FIRM_ONLY_REFORMS),
)
def test_firm_only_parameter_reform_total_and_incidence(parameter, value, expected):
    simulation = Microsimulation(
        dataset=dataset(), reform={parameter: {"2020-01-01.2035-12-31": value}}
    )
    total = np.asarray(simulation.calculate("firm_tax_change_total", YEAR))
    assert total == pytest.approx([expected, expected], abs=0.01)
    incidence = np.asarray(simulation.calculate("firm_tax_incidence", YEAR))
    assert (incidence * HOUSEHOLD_WEIGHTS).sum() == pytest.approx(expected, abs=0.01)


def vat_dataset() -> UKSingleYearDataset:
    """The dataset above with VAT supplies, 2026-27 (20% standard rate,
    registration above 90,000, flat rate scheme joining limit 150,000,
    default flat rate 12%), weights 5 / 7 / 11:

    - firm 1: standard-rated supplies 2,000,000 and input VAT 100,000:
      400,000 - 100,000 = 300,000;
    - firm 2: 95,000 and 5,000, just over the threshold: 19,000 - 5,000 =
      14,000;
    - firm 3: 120,000 on the flat rate scheme: 12% x (120,000 + 24,000) =
      17,280.

    Weighted firm VAT: 5 x 300,000 + 7 x 14,000 + 11 x 17,280 = 1,788,080.
    """
    data = dataset()
    data.firm["firm_standard_rated_supplies"] = [2_000_000.0, 95_000.0, 120_000.0]
    data.firm["firm_input_vat"] = [100_000.0, 5_000.0, 0.0]
    data.firm["firm_uses_flat_rate_scheme"] = [False, False, True]
    return data


VAT_RATE_REFORM = {"gov.hmrc.vat.standard_rate": {"2020-01-01.2035-12-31": 0.25}}
VAT_THRESHOLD_REFORM = {
    "gov.hmrc.vat.registration.threshold": {"2020-01-01.2035-12-31": 100_000}
}


def test_vat_at_baseline_rates_matches_firm_vat_without_a_reform():
    """With no reform, each firm's VAT under reform rules at baseline rates
    is its firm_vat exactly."""
    from policyengine_uk.variables.contrib.policyengine.firm.firm_tax_change_total import (
        _vat_under_reform_rules_at_baseline_rates,
    )

    simulation = Microsimulation(dataset=vat_dataset())
    assert np.asarray(simulation.calculate("firm_vat", YEAR)) == pytest.approx(
        [300_000, 14_000, 17_280], abs=0.01
    )
    firms = simulation.populations["firm"]
    per_firm = _vat_under_reform_rules_at_baseline_rates(firms, firms, YEAR)
    assert per_firm.tolist() == firms("firm_vat", YEAR).tolist()
    assert (per_firm * FIRM_WEIGHTS).sum() == pytest.approx(1_788_080, abs=0.1)


def test_vat_rate_reform_does_not_reach_firm_incidence():
    """VAT rates reach households through vat, so a 25% standard rate moves
    firm_vat (firm 1: 500,000 - 100,000 = 400,000) but not the firm-only
    total."""
    simulation = Microsimulation(dataset=vat_dataset(), reform=VAT_RATE_REFORM)
    assert np.asarray(simulation.calculate("firm_vat", YEAR))[0] == pytest.approx(
        400_000, abs=0.01
    )
    total = np.asarray(simulation.calculate("firm_tax_change_total", YEAR))
    assert total == pytest.approx([0, 0], abs=0.1)


def test_vat_threshold_reform_reaches_firm_incidence():
    """A 100,000 threshold deregisters firm 2 (95,000), which stops paying
    14,000: -7 x 14,000 = -98,000. Firm 3 (120,000) stays registered."""
    simulation = Microsimulation(dataset=vat_dataset(), reform=VAT_THRESHOLD_REFORM)
    assert np.asarray(simulation.calculate("firm_vat_registered", YEAR)).tolist() == [
        True,
        False,
        True,
    ]
    total = np.asarray(simulation.calculate("firm_tax_change_total", YEAR))
    assert total == pytest.approx([-98_000, -98_000], abs=0.1)


VAT_DEREGISTRATION_REFORM = {
    "gov.hmrc.vat.registration.deregistration_threshold": {
        "2020-01-01.2035-12-31": 80_000
    }
}


def vat_dataset_with_liable_firm_2(supplies=95_000.0, liable=True):
    """The VAT dataset with firm 2 at the given supplies and flagged as liable
    to be registered last year."""
    data = vat_dataset()
    data.firm["firm_standard_rated_supplies"] = [2_000_000.0, supplies, 120_000.0]
    data.firm["firm_liable_to_be_vat_registered_last_year"] = [False, liable, False]
    return data


def test_a_deregistration_threshold_cut_registers_a_firm_liable_last_year():
    """Firm 2 at 85,000 is under both thresholds (88,000 and 90,000), so it is
    not registered. Cut the deregistration threshold to 80,000 and, liable
    last year, it stays registered: 7 x (17,000 - 5,000) = 84,000."""
    data = vat_dataset_with_liable_firm_2(supplies=85_000.0)
    baseline = Microsimulation(dataset=data)
    assert not np.asarray(baseline.calculate("firm_vat_registered", YEAR))[1]
    simulation = Microsimulation(dataset=data, reform=VAT_DEREGISTRATION_REFORM)
    assert np.asarray(simulation.calculate("firm_vat_registered", YEAR))[1]
    total = np.asarray(simulation.calculate("firm_tax_change_total", YEAR))
    assert total == pytest.approx([84_000, 84_000], abs=0.1)


def test_a_deregistration_threshold_cut_changes_nothing_without_the_flag():
    """The same reform with firm 2 not flagged leaves it unregistered: 0."""
    data = vat_dataset_with_liable_firm_2(supplies=85_000.0, liable=False)
    simulation = Microsimulation(dataset=data, reform=VAT_DEREGISTRATION_REFORM)
    assert not np.asarray(simulation.calculate("firm_vat_registered", YEAR))[1]
    total = np.asarray(simulation.calculate("firm_tax_change_total", YEAR))
    assert total == pytest.approx([0, 0], abs=0.1)


def test_a_firm_liable_last_year_stays_registered_when_the_threshold_rises():
    """Raising the registration threshold to 100,000 deregisters an unflagged
    firm at 95,000 (see test_vat_threshold_reform_reaches_firm_incidence), but
    firm 2, liable last year, stays registered above the 88,000
    deregistration threshold, so the change is 0."""
    data = vat_dataset_with_liable_firm_2()
    simulation = Microsimulation(dataset=data, reform=VAT_THRESHOLD_REFORM)
    assert np.asarray(simulation.calculate("firm_vat_registered", YEAR)).tolist() == [
        True,
        True,
        True,
    ]
    total = np.asarray(simulation.calculate("firm_tax_change_total", YEAR))
    assert total == pytest.approx([0, 0], abs=0.1)


def rebuild_with_firms(rows=None, ids=None):
    """A modifier that rebuilds a simulation from the VAT dataset with its
    firm rows reordered, or its firms given other ids."""

    def modify(simulation):
        data = vat_dataset()
        if rows is not None:
            data.firm = data.firm.iloc[rows].reset_index(drop=True)
        if ids is not None:
            data.firm["firm_id"] = ids
        simulation.build_from_single_year_dataset(data)

    return modify


def test_firms_are_matched_to_the_baseline_by_id_not_by_row():
    """The same firms in another order, on either side, change nothing: the
    threshold reform still costs 7 x 14,000 = 98,000 (the baseline reversed
    used to give +999,920), and no reform gives 0."""
    reverse = rebuild_with_firms(rows=[2, 1, 0])
    reformed = Microsimulation(dataset=vat_dataset(), reform=VAT_THRESHOLD_REFORM)
    reverse(reformed.baseline)
    assert np.asarray(reformed.baseline.calculate("firm_id", YEAR)).tolist() == [
        3,
        2,
        1,
    ]
    total = np.asarray(reformed.calculate("firm_tax_change_total", YEAR))
    assert total == pytest.approx([-98_000, -98_000], abs=0.1)

    unchanged = Microsimulation(dataset=vat_dataset())
    reverse(unchanged)
    assert np.asarray(unchanged.calculate("firm_vat", YEAR)) == pytest.approx(
        [17_280, 14_000, 300_000], abs=0.01
    )
    for variable in ("firm_tax_change_total", "firm_tax_incidence"):
        assert np.asarray(unchanged.calculate(variable, YEAR)).tolist() == [0, 0]


def test_a_scenario_that_reorders_firms_changes_nothing():
    """The review's case, 2025-26: weights 1 and 4 and taxable sales of
    200,000 and 100,000 give 40,000 + 4 x 20,000 = 120,000 of VAT on both
    sides. Matching rows by position reported +60,000."""
    from policyengine_uk.utils.scenario import Scenario

    def two_firms():
        data = dataset(2025)
        data.firm = pd.DataFrame(
            {
                "firm_id": [1, 2],
                "firm_weight": [1.0, 4.0],
                "firm_standard_rated_supplies": [200_000.0, 100_000.0],
            }
        )
        return data

    def reverse(simulation):
        data = two_firms()
        data.firm = data.firm.iloc[::-1].reset_index(drop=True)
        simulation.build_from_single_year_dataset(data)

    simulation = Microsimulation(
        dataset=two_firms(), scenario=Scenario(simulation_modifier=reverse)
    )
    assert np.asarray(simulation.calculate("firm_id", 2025)).tolist() == [2, 1]
    for side in (simulation, simulation.baseline):
        vat = np.asarray(side.calculate("firm_vat", 2025))
        weight = np.asarray(side.calculate("firm_weight", 2025))
        assert (vat * weight).sum() == pytest.approx(120_000)
    total = np.asarray(simulation.calculate("firm_tax_change_total", 2025))
    assert total.tolist() == [0, 0]


def test_a_baseline_with_other_firms_raises():
    """Three firms on each side, but not the same three."""
    simulation = Microsimulation(dataset=vat_dataset(), reform=VAT_THRESHOLD_REFORM)
    rebuild_with_firms(ids=[1, 2, 99])(simulation.baseline)
    with pytest.raises(ValueError, match="different firms"):
        simulation.calculate("firm_tax_change_total", YEAR)


def large_total_dataset() -> UKSingleYearDataset:
    """About 100 billion of weighted corporation tax (25% x 4 million x
    100,000), which no plastic packaging reform changes, beside one producer
    with 500 chargeable tonnes and a trader on the flat rate scheme."""
    data = dataset(2025)
    data.firm = pd.DataFrame(
        {
            "firm_id": [1, 2, 3],
            "firm_weight": [100_000.0, 1.0, 1.0],
            "firm_taxable_trading_profit": [4_000_000.0, 0.0, 0.0],
            "firm_plastic_packaging_tonnes_total": [0.0, 500.0, 0.0],
            "firm_plastic_packaging_tonnes_chargeable": [0.0, 500.0, 0.0],
            "firm_standard_rated_supplies": [2_000_000.0, 0.0, 95_000.0],
        }
    )
    return data


def test_a_small_change_survives_a_large_unchanged_total():
    """2 more per tonne on 500 tonnes is 1,000. Summed in single precision
    both totals rounded to the same 100 billion, so the change was 0."""
    simulation = Microsimulation(
        dataset=large_total_dataset(),
        reform={"gov.hmrc.plastic_packaging_tax.rate": {"2025": 225.69}},
    )
    per_firm = np.asarray(simulation.baseline.calculate("firm_only_tax", 2025))
    assert per_firm == pytest.approx([1_000_000, 111_845, 0])
    total = np.asarray(simulation.calculate("firm_tax_change_total", 2025))
    assert total == pytest.approx([1_000, 1_000], abs=0.1)
    incidence = np.asarray(simulation.calculate("firm_tax_incidence", 2025))
    assert (incidence * HOUSEHOLD_WEIGHTS).sum() == pytest.approx(1_000, abs=0.1)


def test_a_small_vat_rule_change_survives_a_large_unchanged_total():
    """A 100,000 threshold deregisters the third firm, which owed 20% x
    95,000 = 19,000, beside 40 billion of unchanged VAT."""
    simulation = Microsimulation(
        dataset=large_total_dataset(), reform=VAT_THRESHOLD_REFORM
    )
    total = np.asarray(simulation.calculate("firm_tax_change_total", 2025))
    assert total == pytest.approx([-19_000, -19_000], abs=0.1)


@pytest.mark.parametrize(
    "lever, share",
    [
        ("corporate_incident_tax_change", "capital"),
        ("consumer_incident_tax_change", "consumer"),
    ],
)
def test_the_double_count_guards_see_a_small_change(lever, share):
    """The guards compare the same weighted totals, so a change lost to
    rounding also let a reform through both levers."""
    shares = {
        f"gov.contrib.policyengine.firm_incidence.{name}": {
            FAR_FUTURE: 1 if name == share else 0
        }
        for name in ("capital", "consumer", "labour")
    }
    simulation = Microsimulation(
        dataset=large_total_dataset(),
        reform={
            "gov.hmrc.plastic_packaging_tax.rate": {"2025": 225.69},
            f"gov.contrib.policyengine.budget.{lever}": {FAR_FUTURE: 1},
            **shares,
        },
    )
    with pytest.raises(ValueError, match="counted twice"):
        simulation.calculate("firm_tax_incidence", 2025)


def test_flat_rate_percentage_reform_reaches_firm_incidence():
    """A 15% default flat rate: firm 3 pays 15% x 144,000 = 21,600, 4,320
    more: 11 x 4,320 = 47,520."""
    simulation = Microsimulation(
        dataset=vat_dataset(),
        reform={
            "gov.hmrc.vat.flat_rate.default_sector_rate": {
                "2020-01-01.2035-12-31": 0.15
            }
        },
    )
    total = np.asarray(simulation.calculate("firm_tax_change_total", YEAR))
    assert total == pytest.approx([47_520, 47_520], abs=0.1)


def test_vat_rate_and_threshold_reform_drops_the_interaction():
    """With both, firm 2's deregistration is valued at baseline rates
    (14,000), not at the reform's (95,000 x 25% - 5,000 = 18,750): the total
    is the threshold change alone, -98,000."""
    simulation = Microsimulation(
        dataset=vat_dataset(), reform={**VAT_RATE_REFORM, **VAT_THRESHOLD_REFORM}
    )
    total = np.asarray(simulation.calculate("firm_tax_change_total", YEAR))
    assert total == pytest.approx([-98_000, -98_000], abs=0.1)


def test_vat_threshold_cut_registers_a_partly_exempt_firm():
    """Firm 2 with 85,000 of standard-rated and 15,000 of exempt supplies
    is under the 90,000 threshold. Cut to 80,000, it registers: recovery
    share 85,000 / 100,000 = 85%, so its exempt input tax is 750, within the
    de minimis limits. It deducts all 5,000 of its input VAT and pays
    17,000 - 5,000 = 12,000: 7 x 12,000 = 84,000."""
    data = vat_dataset()
    data.firm.loc[1, "firm_standard_rated_supplies"] = 85_000.0
    data.firm["firm_exempt_supplies"] = [0.0, 15_000.0, 0.0]
    simulation = Microsimulation(
        dataset=data,
        reform={
            "gov.hmrc.vat.registration.threshold": {"2020-01-01.2035-12-31": 80_000}
        },
    )
    assert np.asarray(
        simulation.baseline.calculate("firm_vat_registered", YEAR)
    ).tolist() == [True, False, True]
    assert np.asarray(simulation.calculate("firm_vat", YEAR))[1] == pytest.approx(
        12_000, abs=0.01
    )
    total = np.asarray(simulation.calculate("firm_tax_change_total", YEAR))
    assert total == pytest.approx([84_000, 84_000], abs=0.1)


FAR_FUTURE = "2020-01-01.2035-12-31"


def test_incidence_shares_that_do_not_sum_to_one_raise():
    """The capital, consumer and labour shares must sum to 1, checked even
    when nothing changes."""
    simulation = Microsimulation(
        dataset=dataset(),
        reform={"gov.contrib.policyengine.firm_incidence.capital": {FAR_FUTURE: 0.5}},
    )
    with pytest.raises(ValueError, match="sum to 0.5"):
        simulation.calculate("firm_tax_incidence", YEAR)


def test_an_incidence_share_outside_zero_to_one_raises():
    simulation = Microsimulation(
        dataset=dataset(),
        reform={
            "gov.contrib.policyengine.firm_incidence.capital_foreign_share": {
                FAR_FUTURE: 1.5
            }
        },
    )
    with pytest.raises(ValueError, match="between 0 and 1"):
        simulation.calculate("firm_tax_incidence", YEAR)


def test_foreign_owners_take_part_of_the_capital_incidence():
    """With 58.8% of capital's share abroad (the ONS 2024 figure for UK
    quoted shares), households bear 41.2% of the 285,000:
    285,000 x 0.412 x 0.002 = 234.84 and x 0.004 = 469.68, weighted
    100 x 234.84 + 200 x 469.68 = 117,420. The total is unchanged."""
    simulation = Microsimulation(
        dataset=dataset(),
        reform={
            **CT_REFORM,
            "gov.contrib.policyengine.firm_incidence.capital_foreign_share": {
                FAR_FUTURE: 0.588
            },
        },
    )
    total = np.asarray(simulation.calculate("firm_tax_change_total", YEAR))
    assert total == pytest.approx([285_000, 285_000], abs=0.01)
    incidence = np.asarray(simulation.calculate("firm_tax_incidence", YEAR))
    assert incidence == pytest.approx([234.84, 469.68], abs=0.01)
    assert (incidence * HOUSEHOLD_WEIGHTS).sum() == pytest.approx(117_420, abs=1)


LUMP_SUM = {
    "gov.contrib.policyengine.budget.corporate_incident_tax_change": {FAR_FUTURE: 1}
}


def test_a_firm_reform_with_the_corporate_lump_sum_raises():
    """A corporation tax reform and corporate_incident_tax_change both reach
    households by shareholding, so setting both would count the change
    twice. The firm-side total is still a receipts figure."""
    simulation = Microsimulation(dataset=dataset(), reform={**CT_REFORM, **LUMP_SUM})
    total = np.asarray(simulation.calculate("firm_tax_change_total", YEAR))
    assert total == pytest.approx([285_000, 285_000], abs=0.01)
    with pytest.raises(ValueError, match="corporate_incident_tax_change"):
        simulation.calculate("firm_tax_incidence", YEAR)


def test_the_corporate_lump_sum_alone_does_not_raise():
    simulation = Microsimulation(dataset=dataset(), reform=LUMP_SUM)
    incidence = np.asarray(simulation.calculate("firm_tax_incidence", YEAR))
    assert incidence.tolist() == [0, 0]


OUTTURN_REFORM = {
    "gov.hmrc.business_rates.statistics.revenue.ENGLAND": {FAR_FUTURE: 1e9}
}
MULTIPLIER_REFORM = {"gov.hmrc.business_rates.multipliers.standard": {FAR_FUTURE: 0.50}}


def test_a_multiplier_reform_with_the_business_rates_outturn_raises():
    """Household business_rates reads the outturn; the firm rules read the
    multipliers. Changing both would count one reform twice."""
    simulation = Microsimulation(
        dataset=dataset(), reform={**MULTIPLIER_REFORM, **OUTTURN_REFORM}
    )
    with pytest.raises(ValueError, match="statistics.revenue"):
        simulation.calculate("firm_tax_incidence", YEAR)


@pytest.mark.parametrize("reform", [MULTIPLIER_REFORM, OUTTURN_REFORM])
def test_either_business_rates_lever_alone_does_not_raise(reform):
    simulation = Microsimulation(dataset=dataset(), reform=reform)
    simulation.calculate("firm_tax_incidence", YEAR)


LABOUR_ONLY = {
    "gov.contrib.policyengine.firm_incidence.capital": {FAR_FUTURE: 0},
    "gov.contrib.policyengine.firm_incidence.labour": {FAR_FUTURE: 1},
}


def test_the_corporate_lump_sum_with_no_capital_share_does_not_raise():
    """With the whole firm-side change on workers, nothing is shared by
    shareholding, so a corporation tax reform and the lump sum do not
    overlap. Labour shares are 20,000 and 60,000 out of 100 x 20,000 +
    200 x 60,000 = 14,000,000."""
    simulation = Microsimulation(
        dataset=dataset(), reform={**CT_REFORM, **LUMP_SUM, **LABOUR_ONLY}
    )
    incidence = np.asarray(simulation.calculate("firm_tax_incidence", YEAR))
    assert incidence == pytest.approx(
        [285_000 * 20_000 / 14_000_000, 285_000 * 60_000 / 14_000_000], abs=0.01
    )


def test_the_corporate_lump_sum_with_only_foreign_capital_does_not_raise():
    simulation = Microsimulation(
        dataset=dataset(),
        reform={
            **CT_REFORM,
            **LUMP_SUM,
            "gov.contrib.policyengine.firm_incidence.capital_foreign_share": {
                FAR_FUTURE: 1
            },
        },
    )
    incidence = np.asarray(simulation.calculate("firm_tax_incidence", YEAR))
    assert incidence.tolist() == [0, 0]


EA_CUT = {
    "gov.hmrc.national_insurance.employment_allowance.amount": {FAR_FUTURE: 5_000}
}


def test_an_employment_allowance_reform_with_the_corporate_lump_sum_does_not_raise():
    """The corporate guard compares firm_only_tax, which leaves out the
    Employment Allowance, so an allowance cut beside a lump sum for some
    other corporate tax is not a double count. Firms 1 and 2 lose 5,500
    each: 5 x 5,500 + 7 x 5,500 = 66,000."""
    simulation = Microsimulation(dataset=dataset(), reform={**EA_CUT, **LUMP_SUM})
    total = np.asarray(simulation.calculate("firm_tax_change_total", YEAR))
    assert total == pytest.approx([66_000, 66_000], abs=0.01)
    incidence = np.asarray(simulation.calculate("firm_tax_incidence", YEAR))
    assert incidence == pytest.approx([132, 264], abs=0.01)


def test_a_vat_rule_reform_with_the_corporate_lump_sum_does_not_raise():
    simulation = Microsimulation(
        dataset=vat_dataset(), reform={**VAT_THRESHOLD_REFORM, **LUMP_SUM}
    )
    assert np.any(np.asarray(simulation.calculate("firm_tax_change_total", YEAR)))
    simulation.calculate("firm_tax_incidence", YEAR)


CONSUMER_LUMP_SUM = {
    "gov.contrib.policyengine.budget.consumer_incident_tax_change": {FAR_FUTURE: 1}
}
CONSUMER_HALF = {
    "gov.contrib.policyengine.firm_incidence.capital": {FAR_FUTURE: 0.5},
    "gov.contrib.policyengine.firm_incidence.consumer": {FAR_FUTURE: 0.5},
}


def test_a_vat_rule_reform_with_the_consumer_lump_sum_raises():
    """A VAT rule change and consumer_incident_tax_change both reach
    households by consumption_shareholding once the consumer share is
    above 0."""
    simulation = Microsimulation(
        dataset=vat_dataset(),
        reform={**VAT_THRESHOLD_REFORM, **CONSUMER_LUMP_SUM, **CONSUMER_HALF},
    )
    with pytest.raises(ValueError, match="consumer_incident_tax_change"):
        simulation.calculate("firm_tax_incidence", YEAR)


def test_a_vat_rule_reform_with_the_consumer_lump_sum_and_no_consumer_share_does_not_raise():
    simulation = Microsimulation(
        dataset=vat_dataset(), reform={**VAT_THRESHOLD_REFORM, **CONSUMER_LUMP_SUM}
    )
    simulation.calculate("firm_tax_incidence", YEAR)


def test_a_corporation_tax_reform_with_the_consumer_lump_sum_does_not_raise():
    """A corporation tax rise moves no consumer-type firm tax, so a consumer
    lump sum for something the firm side does not model (fuel duty, say)
    can sit beside it. Capital's half of 285,000 by shareholding: 285 and
    570; the dataset has no consumption, so the consumer half is 0."""
    simulation = Microsimulation(
        dataset=dataset(),
        reform={**CT_REFORM, **CONSUMER_LUMP_SUM, **CONSUMER_HALF},
    )
    incidence = np.asarray(simulation.calculate("firm_tax_incidence", YEAR))
    assert incidence == pytest.approx([285, 570], abs=0.01)


OBR_BUSINESS_RATES_GROWTH = {
    "gov.economic_assumptions.yoy_growth.obr.business_rates.great_britain": {
        FAR_FUTURE: 0.10
    }
}


def test_an_obr_business_rates_forecast_with_a_multiplier_reform_raises():
    """The outturn series are projected with the OBR business rates
    forecast, so a forecast change moves household business_rates as an
    outturn change does, and with a multiplier reform it raises."""
    simulation = Microsimulation(
        dataset=dataset(), reform={**MULTIPLIER_REFORM, **OBR_BUSINESS_RATES_GROWTH}
    )
    with pytest.raises(ValueError, match="statistics.revenue"):
        simulation.calculate("firm_tax_incidence", YEAR)


@pytest.mark.parametrize(
    "reform, expected",
    [
        # At 25% its turnover including VAT is 237,500, over the 230,000
        # leaving limit, but the rates reach households through vat. At
        # baseline rates nothing changes.
        (VAT_RATE_REFORM, 0),
        # At a limit of 200,000 it leaves and pays 190,000 x 20% = 38,000, not
        # 12% x 228,000 = 27,360: 11 x 10,640.
        (
            {
                "gov.hmrc.vat.flat_rate.leave_threshold": {
                    "2020-01-01.2035-12-31": 200_000
                }
            },
            117_040,
        ),
    ],
    ids=["rate", "leaving_limit"],
)
def test_a_continuing_flat_rate_member_is_tested_at_baseline_rates(reform, expected):
    data = vat_dataset()
    data.firm.loc[2, "firm_standard_rated_supplies"] = 190_000.0
    data.firm["firm_flat_rate_scheme_continuing_member"] = [False, False, True]
    simulation = Microsimulation(dataset=data, reform=reform)
    baseline = np.asarray(simulation.baseline.calculate("firm_vat", YEAR))
    assert baseline[2] == pytest.approx(27_360, abs=0.01)
    total = np.asarray(simulation.calculate("firm_tax_change_total", YEAR))
    assert total == pytest.approx([expected, expected], abs=0.1)


def test_a_supplied_flat_rate_eligibility_stands_in_the_vat_rule_change():
    """Firm 3 is over the joining limit but supplied as eligible, so a rate
    reform leaves it in the scheme in the rule change too."""
    data = vat_dataset()
    data.firm.loc[2, "firm_standard_rated_supplies"] = 190_000.0
    data.firm["firm_flat_rate_scheme_eligible"] = [False, False, True]
    simulation = Microsimulation(dataset=data, reform=VAT_RATE_REFORM)
    total = np.asarray(simulation.calculate("firm_tax_change_total", YEAR))
    assert total == pytest.approx([0, 0], abs=0.1)
