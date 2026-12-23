"""Gate for the W6 medicines family: payments under the voluntary scheme for
branded medicines (VPAG) and the statutory scheme (SI 2018/345).

Every new input defaults to 0 or false (the first-half sales share defaults to
0.5), so with the inputs unset each payment is 0, even under a reform to its
rates. A reform to one scheme's parameter moves only that scheme's payment.
The payments reach the firm totals through the fee table's `variable` rows,
which the lead adds, so this file does not test the totals.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

ALWAYS = "2015-01-01.2035-12-31"
YEARS = (2026, 2027)
PAYMENTS = (
    "firm_vpag_payment",
    "firm_statutory_medicines_scheme_payment",
    "firm_vpag_investment_programme_element",
)
VPAG = "gov.dhsc.branded_medicines.vpag"
SS = "gov.dhsc.branded_medicines.statutory"

# One reform per parameter, and the variable (or variables) it should move.
REFORMS = {
    f"{VPAG}.headline_rate": (0.2, "firm_vpag_payment"),
    f"{VPAG}.older_basic_rate": (0.2, "firm_vpag_payment"),
    f"{VPAG}.older_top_up_max_rate": (0.01, "firm_vpag_payment"),
    f"{VPAG}.small_company_threshold": (
        500_000_000,
        ("firm_vpag_payment", "firm_vpag_investment_programme_element"),
    ),
    f"{VPAG}.investment_programme_rate": (
        0.02,
        ("firm_vpag_payment", "firm_vpag_investment_programme_element"),
    ),
    f"{SS}.newer_rate": (0.3, "firm_statutory_medicines_scheme_payment"),
    f"{SS}.reduced_second_half_rate": (
        0.2,
        "firm_statutory_medicines_scheme_payment",
    ),
    f"{SS}.older_rate": (0.2, "firm_statutory_medicines_scheme_payment"),
    f"{SS}.older_top_up_max_rate": (
        0.01,
        "firm_statutory_medicines_scheme_payment",
    ),
    f"{SS}.small_supplier_threshold": (
        500_000_000,
        "firm_statutory_medicines_scheme_payment",
    ),
}


def both_years(value):
    return {year: value for year in YEARS}


SALES = {
    "firm_nhs_sales_newer_medicines": both_years(100_000_000),
    "firm_nhs_sales_older_medicines": both_years(50_000_000),
    "firm_older_medicines_top_up_rate": both_years(0.05),
}

FIRMS = {
    "vpag_member": {"firm_in_vpag": both_years(True), **SALES},
    "statutory": dict(SALES),
}

FIRMS_WITHOUT_INPUTS = {
    "vpag_flag_only": {"firm_in_vpag": both_years(True)},
    "company": {"firm_turnover": both_years(2_000_000)},
}


def values(simulation, variable, year):
    return np.asarray(simulation.calculate(variable, year), dtype=float)


def one_firm(year, **inputs):
    firm = {name: {year: value} for name, value in inputs.items()}
    return Simulation(situation={"firms": {"firm": firm}})


@pytest.fixture(scope="module")
def baseline():
    return Simulation(situation={"firms": FIRMS})


# Hand-computed cases from the law


def test_vpag_2026(baseline):
    # 14.5% x £100m + (10% + 5% top-up) x £50m, plus the 1.0% investment
    # programme premium on £150m (scheme text paras 4.3 and 5.3).
    assert values(baseline, "firm_vpag_payment", 2026) == pytest.approx(
        [14_500_000 + 7_500_000 + 1_500_000, 0]
    )


def test_vpag_2027_headline_is_zero_but_older_medicines_still_pay(baseline):
    # 0% x £100m + 15% x £50m, plus the 0.9% premium on £150m.
    assert values(baseline, "firm_vpag_payment", 2027) == pytest.approx(
        [7_500_000 + 1_350_000, 0]
    )


def test_vpag_investment_programme_element(baseline):
    # 1.0% (2026) and 0.9% (2027) of £150m eligible sales.
    assert values(
        baseline, "firm_vpag_investment_programme_element", 2026
    ) == pytest.approx([1_500_000, 0])
    assert values(
        baseline, "firm_vpag_investment_programme_element", 2027
    ) == pytest.approx([1_350_000, 0])


def test_vpag_investment_programme_ends_after_2028():
    sim = Simulation(
        situation={
            "firms": {
                "firm": {
                    "firm_in_vpag": {2029: True},
                    "firm_nhs_sales_newer_medicines": {2029: 100_000_000},
                    "firm_branded_medicines_sales_for_size_test": {2029: 100_000_000},
                }
            }
        }
    )
    assert values(sim, "firm_vpag_investment_programme_element", 2029)[0] == 0


def test_statutory_2026_with_sales_spread_evenly(baseline):
    # Newer: half at 24.3% (Jan to Jun) and half at 8.7% (reg 3(1AB), as the
    # firm paid 24.3% in the first half) = 16.5% x £100m. Older: 11% + 5%.
    assert values(
        baseline, "firm_statutory_medicines_scheme_payment", 2026
    ) == pytest.approx([0, 16_500_000 + 8_000_000])


def test_statutory_2027(baseline):
    # 16.5% x £100m + (10.9% + 5%) x £50m.
    assert values(
        baseline, "firm_statutory_medicines_scheme_payment", 2027
    ) == pytest.approx([0, 16_500_000 + 7_950_000])


def test_statutory_2026_quarter_of_sales_in_first_half():
    simulation = one_firm(
        2026,
        firm_nhs_sales_newer_medicines=100_000_000,
        firm_nhs_sales_first_half_share=0.25,
    )
    # 25% x 24.3% + 75% x 8.7% = 12.6%.
    assert values(
        simulation, "firm_statutory_medicines_scheme_payment", 2026
    ) == pytest.approx([12_600_000])


def test_statutory_2026_no_first_half_sales_pays_16_5_percent():
    simulation = one_firm(
        2026,
        firm_nhs_sales_newer_medicines=100_000_000,
        firm_nhs_sales_first_half_share=0,
    )
    assert values(
        simulation, "firm_statutory_medicines_scheme_payment", 2026
    ) == pytest.approx([16_500_000])


@pytest.mark.parametrize(
    "in_vpag, variable, rate",
    [
        # VPAG: 14.5% headline plus the 1.0% investment programme premium.
        (True, "firm_vpag_payment", 0.145 + 0.01),
        (False, "firm_statutory_medicines_scheme_payment", 0.165),
    ],
)
def test_small_company_threshold_at_6m(in_vpag, variable, rate):
    below = one_firm(
        2026, firm_in_vpag=in_vpag, firm_nhs_sales_newer_medicines=5_999_999
    )
    at = one_firm(2026, firm_in_vpag=in_vpag, firm_nhs_sales_newer_medicines=6_000_000)
    assert values(below, variable, 2026) == [0]
    assert values(at, variable, 2026) == pytest.approx([rate * 6_000_000])


def test_new_active_substance_sales_count_for_size_but_are_not_charged():
    simulation = one_firm(
        2026,
        firm_in_vpag=True,
        firm_nhs_sales_newer_medicines=1_000_000,
        firm_nhs_sales_new_active_substances=5_000_000,
    )
    # 14.5% headline plus 1.0% premium, on the £1m of newer medicines only.
    assert values(simulation, "firm_vpag_payment", 2026) == pytest.approx([155_000])


def test_top_up_rate_is_capped_at_25_percent():
    simulation = one_firm(
        2027,
        firm_nhs_sales_older_medicines=10_000_000,
        firm_older_medicines_top_up_rate=0.4,
    )
    # (10.9% + 25%) x £10m.
    assert values(
        simulation, "firm_statutory_medicines_scheme_payment", 2027
    ) == pytest.approx([3_590_000])


def test_firm_is_in_one_scheme_only(baseline):
    for year in YEARS:
        vpag = values(baseline, "firm_vpag_payment", year)
        statutory = values(baseline, "firm_statutory_medicines_scheme_payment", year)
        assert not (vpag * statutory).any()


# Zero with the inputs unset


@pytest.mark.parametrize("year", YEARS)
@pytest.mark.parametrize("variable", PAYMENTS)
def test_zero_with_inputs_unset(variable, year):
    simulation = Simulation(situation={"firms": FIRMS_WITHOUT_INPUTS})
    assert values(simulation, variable, year).tolist() == [0, 0]


@pytest.mark.parametrize("variable", PAYMENTS)
def test_zero_with_inputs_unset_under_rate_reform(variable):
    reform = {
        path: {ALWAYS: value}
        for path, (value, _) in REFORMS.items()
        if not path.endswith("threshold")
    }
    simulation = Simulation(situation={"firms": FIRMS_WITHOUT_INPUTS}, reform=reform)
    for year in YEARS:
        assert values(simulation, variable, year).tolist() == [0, 0]


# A reform to each parameter moves only its own variable


@pytest.mark.parametrize("path", sorted(REFORMS))
def test_a_reform_moves_only_its_own_variable(path):
    value, targets = REFORMS[path]
    targets = (targets,) if isinstance(targets, str) else targets
    simulation = Simulation(situation={"firms": FIRMS}, reform={path: {ALWAYS: value}})
    changes = {
        variable: values(simulation, variable, 2026)
        - values(simulation.baseline, variable, 2026)
        for variable in PAYMENTS
    }
    for target in targets:
        assert changes[target].any(), target
    for variable, change in changes.items():
        if variable not in targets:
            assert not change.any(), variable


# Other years: every payment resolves, with inputs set and unset


def test_statutory_2025_hand_case():
    simulation = one_firm(
        2025,
        firm_nhs_sales_newer_medicines=100_000_000,
        firm_nhs_sales_older_medicines=10_000_000,
    )
    # Newer: half at 15.5% and half at 31.3% (reg 3(1AB) for July to
    # December 2025) = 23.4%; older 10.6%.
    assert values(
        simulation, "firm_statutory_medicines_scheme_payment", 2025
    ) == pytest.approx([23_400_000 + 1_060_000])


@pytest.mark.parametrize("year", (2023, 2024, 2025, 2028, 2030))
def test_every_payment_resolves_in_other_years(year):
    firms = {
        "vpag_member": {
            "firm_in_vpag": {year: True},
            "firm_nhs_sales_newer_medicines": {year: 100_000_000},
            "firm_nhs_sales_older_medicines": {year: 50_000_000},
        },
        "statutory": {
            "firm_nhs_sales_newer_medicines": {year: 100_000_000},
            "firm_nhs_sales_older_medicines": {year: 50_000_000},
        },
        "unset": {},
    }
    simulation = Simulation(situation={"firms": firms})
    for variable in PAYMENTS:
        result = values(simulation, variable, year)
        assert np.isfinite(result).all(), variable
        assert result[2] == 0, variable
