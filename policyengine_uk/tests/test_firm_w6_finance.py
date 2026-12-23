"""Gate for the W6 finance family: the Bank of England levy, PRA and FCA
periodic fees, the FSCS levy, the FOS general levy and the levies the FCA
collects for others (money guidance, debt advice, devolved debt advice,
pensions guidance and illegal money lending).

Every input defaults to 0 or false, so a firm that supplies none pays
nothing, and no existing total moves. Hand-computed cases follow the
rates read at source for 2026/27 (2025/26 also for the Bank of England
levy). A reform to each rate moves only its own variable.
"""

import numpy as np
import pytest
from policyengine_core.reforms import Reform

from policyengine_uk import CountryTaxBenefitSystem, Simulation

YEAR = 2026
ALWAYS = "2020-01-01.2035-12-31"
CHARGES = (
    "firm_bank_of_england_levy",
    "firm_pra_periodic_fees",
    "firm_fca_periodic_fees",
    "firm_fscs_levy",
    "firm_fos_levy",
    "firm_money_guidance_levy",
    "firm_debt_advice_levy",
    "firm_devolved_debt_advice_levy",
    "firm_pensions_guidance_levy",
    "firm_illegal_money_lending_levy",
)
INPUTS = (
    "firm_boe_levy_liability_base",
    "firm_is_pra_authorised",
    "firm_is_fca_fee_payer",
    "firm_fca_fee_block_cc1",
    "firm_fca_fee_block_cc2",
    "firm_fees_modified_eligible_liabilities",
    "firm_fees_home_finance_transactions",
    "firm_fees_general_insurance_premiums",
    "firm_fees_general_insurance_liabilities",
    "firm_fees_life_insurance_premiums",
    "firm_fees_life_insurance_liabilities",
    "firm_fees_funds_under_management",
    "firm_fees_advisory_annual_income",
    "firm_fees_consumer_credit_income",
    "firm_fees_secured_residential_lending",
    "firm_fees_consumer_credit_lending",
    "firm_fos_relevant_accounts",
    "firm_fca_periodic_fees_other_blocks",
    "firm_pra_periodic_fees_other_blocks",
    "firm_fos_levy_other_blocks",
    "firm_fscs_levy_amount",
    "firm_is_credit_union",
    "firm_is_small_friendly_society",
)

FIRMS_WITHOUT_INPUTS = {
    "bank": {
        "firm_is_bank": {YEAR: True},
        "firm_taxable_trading_profit": {YEAR: 200_000_000},
        "firm_paybill": {YEAR: 5_000_000},
        "firm_employees": {YEAR: 50},
    },
    "company": {
        "firm_taxable_trading_profit": {YEAR: 1_000_000},
        "firm_paybill": {YEAR: 400_000},
        "firm_employees": {YEAR: 10},
    },
    "sole_trader": {
        "firm_legal_form": {YEAR: "SOLE_TRADER"},
        "firm_taxable_trading_profit": {YEAR: 60_000},
    },
}


def firms_with_inputs(year=YEAR):
    return {
        "bank": {
            "firm_is_pra_authorised": {year: True},
            "firm_boe_levy_liability_base": {year: 10_600_000_000},
            "firm_fees_modified_eligible_liabilities": {year: 2_000_000_000},
            "firm_fees_home_finance_transactions": {year: 10_000},
            "firm_fos_relevant_accounts": {year: 2_000_000},
            "firm_fees_secured_residential_lending": {year: 5_000_000_000},
        },
        "insurer": {
            "firm_is_pra_authorised": {year: True},
            "firm_fees_general_insurance_premiums": {year: 200_000_000},
            "firm_fees_general_insurance_liabilities": {year: 300_000_000},
            "firm_fees_life_insurance_premiums": {year: 50_000_000},
            "firm_fees_life_insurance_liabilities": {year: 400_000_000},
            "firm_fscs_levy_amount": {year: 250_000},
        },
        "small_insurer": {
            "firm_fees_general_insurance_premiums": {year: 100_000},
            "firm_fees_life_insurance_premiums": {year: 1_000_000},
            "firm_fos_relevant_accounts": {year: 100},
        },
        "adviser": {
            "firm_is_fca_fee_payer": {year: True},
            "firm_fca_fee_block_cc2": {year: True},
            "firm_fees_funds_under_management": {year: 500_000_000},
            "firm_fees_advisory_annual_income": {year: 2_000_000},
            "firm_fees_consumer_credit_income": {year: 1_000_000},
            "firm_fees_consumer_credit_lending": {year: 20_000_000},
        },
        "limited_lender": {
            "firm_fca_fee_block_cc1": {year: True},
            "firm_fees_consumer_credit_income": {year: 400_000},
        },
        "large_bank": {
            "firm_is_pra_authorised": {year: True},
            "firm_fees_modified_eligible_liabilities": {year: 20_000_000_000},
        },
        "cc2_lender": {
            "firm_fca_fee_block_cc2": {year: True},
            "firm_fees_consumer_credit_income": {year: 300_000},
        },
    }


# Hand-computed 2026/27 amounts for the seven firms above, in order: bank,
# insurer, small_insurer, adviser, limited_lender, large_bank, cc2_lender. Bases are in £ million
# (MELs, premiums, liabilities, FuM, lending) or £ thousand (income) above
# each threshold.
PRA_A1 = 1_570 * 32.358 + 420 * 40.448  # MELs £2,000m: £10m-£1,580m and above
FCA_A1 = 1_570 * 16.092 + 420 * 20.115
# MELs £20,000m reach the top tranche (above £13,400m).
PRA_A1_LARGE = 1_570 * 32.358 + 11_820 * 40.448 + 6_600 * 53.391
FCA_A1_LARGE = 1_570 * 16.092 + 11_820 * 20.115 + 6_600 * 26.552
EXPECTED = {
    # AL x (base - £600m) / TEL, with TEL £3,417,960m.
    "firm_bank_of_england_levy": [700e6 * 10_000e6 / 3_417_960e6, 0, 0, 0, 0, 0, 0],
    # Minimum £600 + tariffs; Future Banking Data fee is 3.094% of A1 fees.
    "firm_pra_periodic_fees": [
        600 + PRA_A1 * 1.03094,
        600 + 199.5 * 430.70 + 299 * 27.66 + 49 * 235.06 + 399 * 16.89,
        0,
        0,
        0,
        600 + PRA_A1_LARGE * 1.03094,
        0,
    ],
    "firm_fca_periodic_fees": [
        1_100 + FCA_A1 + (10_000 - 50) * 3.805,
        1_100 + 199.5 * 321.042 + 299 * 20.607 + 49 * 194.3042 + 399 * 13.682,
        0,  # premiums at or below the A.3 and A.4 thresholds; no minimum fee
        # FCA-authorised: AP.0 is £0.10094 per £1 of A.7, A.13 and CC2 fees.
        2_200 + (490 * 4.508 + 1_900 * 2.697 + 750 * 1.422) * 1.10094,
        1_100 + 150 * 0.5079,  # CC1 is not an AP.0 block
        1_100 + FCA_A1_LARGE,
        2_200 + 50 * 1.422 * 1.10094,  # CC2 only: the £2,200 flat fee
    ],
    "firm_fscs_levy": [0, 250_000, 0, 0, 0, 0, 0],
    "firm_fos_levy": [
        2_000_000 * 0.0859,
        200_000 * 0.228 + 50_000 * 0.0163,
        100 + 130 + 100,  # three minimum levies
        35 + 750 * 1.029,
        55,
        0,
        35 + 50 * 1.029,
    ],
    "firm_money_guidance_levy": [
        1_990 * 1.076 + 9_950 * 0.655 + 10,
        199.5 * 20.46 + 299 * 1.32 + 49 * 12.04 + 399 * 0.848 + 10,
        10,
        490 * 0.091 + 1_900 * 0.0558 + 10 + (10 + 750 * 0.0923),
        10 + 150 * 0.0923,
        19_990 * 1.076 + 10,
        10 + 50 * 0.0923,
    ],
    "firm_debt_advice_levy": [5_000 * 35.2968, 0, 0, 20 * 205.4072, 0, 0, 0],
    "firm_devolved_debt_advice_levy": [5_000 * 5.43, 0, 0, 20 * 31.60, 0, 0, 0],
    "firm_pensions_guidance_levy": [
        1_990 * 2.143,
        49 * 48.86,
        0,
        490 * 0.6274 + 1_900 * 0.1094,
        0,
        19_990 * 2.143,
        0,
    ],
    "firm_illegal_money_lending_levy": [0, 0, 0, 10 + 750 * 0.25, 5, 0, 10 + 50 * 0.25],
}

# One reform per rate parameter, and the charge it should move.
RATE_REFORMS = {
    "gov.boe.levy.threshold": (1_000_000_000, "firm_bank_of_england_levy"),
    "gov.boe.levy.anticipated_levy_requirement": (800e6, "firm_bank_of_england_levy"),
    "gov.boe.levy.total_eligible_liabilities": (4e12, "firm_bank_of_england_levy"),
    "gov.pra.periodic_fees.minimum_fee": (700, "firm_pra_periodic_fees"),
    "gov.pra.periodic_fees.a1[1].rate": (40, "firm_pra_periodic_fees"),
    "gov.pra.periodic_fees.a1[2].rate": (50, "firm_pra_periodic_fees"),
    "gov.pra.periodic_fees.a1[3].rate": (60, "firm_pra_periodic_fees"),
    "gov.pra.periodic_fees.a3_premiums[1].rate": (500, "firm_pra_periodic_fees"),
    "gov.pra.periodic_fees.a3_liabilities[1].rate": (30, "firm_pra_periodic_fees"),
    "gov.pra.periodic_fees.a4_premiums[1].rate": (300, "firm_pra_periodic_fees"),
    "gov.pra.periodic_fees.a4_liabilities[1].rate": (20, "firm_pra_periodic_fees"),
    "gov.pra.periodic_fees.future_banking_data_rate": (0.05, "firm_pra_periodic_fees"),
    "gov.fca.periodic_fees.minimum_fee": (2_500, "firm_fca_periodic_fees"),
    "gov.fca.periodic_fees.minimum_fee_pra_authorised": (
        1_200,
        "firm_fca_periodic_fees",
    ),
    "gov.fca.periodic_fees.cc1_fee": (1_200, "firm_fca_periodic_fees"),
    "gov.fca.periodic_fees.cc1[1].rate": (0.6, "firm_fca_periodic_fees"),
    "gov.fca.periodic_fees.cc2[1].rate": (1.5, "firm_fca_periodic_fees"),
    "gov.fca.periodic_fees.a1[1].rate": (17, "firm_fca_periodic_fees"),
    "gov.fca.periodic_fees.a1[2].rate": (21, "firm_fca_periodic_fees"),
    "gov.fca.periodic_fees.a1[3].rate": (30, "firm_fca_periodic_fees"),
    "gov.fca.periodic_fees.a2[1].rate": (4, "firm_fca_periodic_fees"),
    "gov.fca.periodic_fees.a3_premiums[1].rate": (330, "firm_fca_periodic_fees"),
    "gov.fca.periodic_fees.a3_liabilities[1].rate": (21, "firm_fca_periodic_fees"),
    "gov.fca.periodic_fees.a4_premiums[1].rate": (200, "firm_fca_periodic_fees"),
    "gov.fca.periodic_fees.a4_liabilities[1].rate": (14, "firm_fca_periodic_fees"),
    "gov.fca.periodic_fees.a7[1].rate": (5, "firm_fca_periodic_fees"),
    "gov.fca.periodic_fees.a13[1].rate": (3, "firm_fca_periodic_fees"),
    "gov.fos.levy.block_1_rate": (0.09, "firm_fos_levy"),
    "gov.fos.levy.block_1_minimum": (120, "firm_fos_levy"),
    "gov.fos.levy.block_2_rate": (0.3, "firm_fos_levy"),
    "gov.fos.levy.block_2_minimum": (120, "firm_fos_levy"),
    "gov.fos.levy.block_4_rate": (0.02, "firm_fos_levy"),
    "gov.fos.levy.block_4_minimum": (150, "firm_fos_levy"),
    "gov.fos.levy.block_19_flat": (60, "firm_fos_levy"),
    "gov.fos.levy.block_20_flat": (40, "firm_fos_levy"),
    "gov.fos.levy.block_20[1].rate": (1.1, "firm_fos_levy"),
    "gov.fca.money_guidance_levy.minimum": (12, "firm_money_guidance_levy"),
    "gov.fca.money_guidance_levy.a1[1].rate": (1.2, "firm_money_guidance_levy"),
    "gov.fca.money_guidance_levy.a2[1].rate": (0.7, "firm_money_guidance_levy"),
    "gov.fca.money_guidance_levy.a3_premiums[1].rate": (21, "firm_money_guidance_levy"),
    "gov.fca.money_guidance_levy.a3_liabilities[1].rate": (
        1.4,
        "firm_money_guidance_levy",
    ),
    "gov.fca.money_guidance_levy.a4_premiums[1].rate": (13, "firm_money_guidance_levy"),
    "gov.fca.money_guidance_levy.a4_liabilities[1].rate": (
        0.9,
        "firm_money_guidance_levy",
    ),
    "gov.fca.money_guidance_levy.a7[1].rate": (0.1, "firm_money_guidance_levy"),
    "gov.fca.money_guidance_levy.a13[1].rate": (0.06, "firm_money_guidance_levy"),
    "gov.fca.money_guidance_levy.cc[1].rate": (0.1, "firm_money_guidance_levy"),
    "gov.fca.debt_advice_levy.a2[0].rate": (36, "firm_debt_advice_levy"),
    "gov.fca.debt_advice_levy.cc3[0].rate": (210, "firm_debt_advice_levy"),
    "gov.fca.devolved_debt_advice_levy.a2[0].rate": (
        6,
        "firm_devolved_debt_advice_levy",
    ),
    "gov.fca.devolved_debt_advice_levy.cc3[0].rate": (
        32,
        "firm_devolved_debt_advice_levy",
    ),
    "gov.fca.pensions_guidance_levy.a1[1].rate": (2.2, "firm_pensions_guidance_levy"),
    "gov.fca.pensions_guidance_levy.a4_premiums[1].rate": (
        50,
        "firm_pensions_guidance_levy",
    ),
    "gov.fca.pensions_guidance_levy.a7[1].rate": (0.7, "firm_pensions_guidance_levy"),
    "gov.fca.pensions_guidance_levy.a13[1].rate": (0.12, "firm_pensions_guidance_levy"),
    "gov.fca.illegal_money_lending_levy.cc1_flat": (
        6,
        "firm_illegal_money_lending_levy",
    ),
    "gov.fca.illegal_money_lending_levy.cc2_flat": (
        12,
        "firm_illegal_money_lending_levy",
    ),
    "gov.fca.illegal_money_lending_levy.cc2[1].rate": (
        0.3,
        "firm_illegal_money_lending_levy",
    ),
}


def values(simulation, variable, year=YEAR):
    return np.asarray(simulation.calculate(variable, year), dtype=float)


class NeutraliseCharges(Reform):
    def apply(self):
        for variable in CHARGES:
            self.neutralize_variable(variable)


# With the inputs unset


@pytest.fixture(scope="module")
def unset():
    return Simulation(situation={"firms": FIRMS_WITHOUT_INPUTS})


@pytest.mark.parametrize("variable", CHARGES)
def test_charges_are_zero_with_inputs_unset(unset, variable):
    assert values(unset, variable).tolist() == [0, 0, 0]


@pytest.mark.parametrize("variable", ("firm_tax", "firm_only_tax"))
def test_tax_totals_do_not_include_the_charges(variable):
    """The charges reach firm_statutory_fees and firm_statutory_levies
    through the fee table, never the tax totals: neutralising them with
    every base supplied leaves the totals unchanged."""
    situation = {"firms": {**FIRMS_WITHOUT_INPUTS, **firms_with_inputs()}}
    with_charges = Simulation(situation=situation)
    without = Simulation(situation=situation, reform=NeutraliseCharges)
    assert values(with_charges, "firm_fca_periodic_fees").sum() > 0
    assert values(with_charges, variable).sum() > 0
    assert np.array_equal(values(with_charges, variable), values(without, variable))


def test_rate_reforms_leave_charges_at_zero_with_inputs_unset():
    reform = {path: {ALWAYS: value} for path, (value, _) in RATE_REFORMS.items()}
    simulation = Simulation(situation={"firms": FIRMS_WITHOUT_INPUTS}, reform=reform)
    for variable in CHARGES:
        assert values(simulation, variable).tolist() == [0, 0, 0], variable


# Hand-computed cases


@pytest.fixture(scope="module")
def baseline_with_inputs():
    return Simulation(situation={"firms": firms_with_inputs()})


@pytest.mark.parametrize("variable", CHARGES)
def test_hand_computed_2026_27(baseline_with_inputs, variable):
    assert values(baseline_with_inputs, variable) == pytest.approx(
        EXPECTED[variable], rel=1e-5, abs=1e-6
    )


def test_bank_of_england_levy_2025_26():
    simulation = Simulation(situation={"firms": firms_with_inputs(2025)})
    # £596m x £10,000m / £3,268,743m.
    assert values(simulation, "firm_bank_of_england_levy", 2025)[0] == pytest.approx(
        596e6 * 10_000e6 / 3_268_743e6, rel=1e-5
    )


@pytest.mark.parametrize(
    "base, expected",
    [
        (600_000_000, 0),  # "up to and including £600 million": nil
        (601_000_000, 1_000_000 * 700e6 / 3_417_960e6),  # £1m above
    ],
)
def test_bank_of_england_levy_threshold(base, expected):
    simulation = Simulation(
        situation={"firms": {"bank": {"firm_boe_levy_liability_base": {YEAR: base}}}}
    )
    levy = values(simulation, "firm_bank_of_england_levy")[0]
    assert levy == pytest.approx(expected, rel=1e-4, abs=1e-9)


def test_years_before_verified_rates_give_zero():
    year = 2024
    simulation = Simulation(situation={"firms": firms_with_inputs(year)})
    for variable in CHARGES:
        if variable == "firm_fscs_levy":
            continue  # a supplied amount, not a dated rule
        assert not values(simulation, variable, year).any(), (variable, year)


def test_unpublished_later_years_carry_the_last_rates_forward():
    # 2027-28 rates are not published: the last published rates carry forward.
    for variable in CHARGES:
        if variable == "firm_fscs_levy":
            continue
        later = Simulation(situation={"firms": firms_with_inputs(2027)})
        latest = Simulation(situation={"firms": firms_with_inputs(YEAR)})
        np.testing.assert_allclose(
            values(later, variable, 2027),
            values(latest, variable, YEAR),
            err_msg=variable,
        )


def test_amounts_supplied_for_other_blocks_are_added():
    simulation = Simulation(
        situation={
            "firms": {
                "firm": {
                    "firm_is_pra_authorised": {YEAR: True},
                    "firm_fca_periodic_fees_other_blocks": {YEAR: 1_000},
                    "firm_pra_periodic_fees_other_blocks": {YEAR: 2_000},
                    "firm_fos_levy_other_blocks": {YEAR: 300},
                }
            }
        }
    )
    assert values(simulation, "firm_fca_periodic_fees")[0] == pytest.approx(
        1_100 + 1_000
    )
    assert values(simulation, "firm_pra_periodic_fees")[0] == pytest.approx(600 + 2_000)
    assert values(simulation, "firm_fos_levy")[0] == pytest.approx(300)


# A reform to each rate, with every base supplied


@pytest.mark.parametrize("path", sorted(RATE_REFORMS))
def test_a_rate_reform_moves_only_its_own_charge(path):
    value, target = RATE_REFORMS[path]
    simulation = Simulation(
        situation={"firms": firms_with_inputs()}, reform={path: {ALWAYS: value}}
    )
    baseline = simulation.baseline
    changes = {
        variable: values(simulation, variable) - values(baseline, variable)
        for variable in CHARGES
    }
    assert np.abs(changes[target]).max() > 1e-3, target
    for variable, change in changes.items():
        if variable != target:
            assert not change.any(), variable


# Structure


def test_inputs_are_hidden_and_default_to_zero():
    system = CountryTaxBenefitSystem()
    for name in INPUTS:
        variable = system.variables[name]
        assert variable.hidden_input, name
        assert not variable.default_value, name
        assert variable.entity.key == "firm", name
    for name in CHARGES:
        variable = system.variables[name]
        assert variable.documentation and variable.reference, name


@pytest.mark.parametrize(
    "path, date, amount",
    [
        ("gov.pra.periodic_fees.annual_funding_requirement", "2026-04-30", 329_200_000),
        ("gov.fos.levy.general_levy_total", "2026-04-30", 86_000_000),
        ("gov.fscs.levy.total", "2026-04-30", 247_000_000),
    ],
)
def test_memo_totals_are_outside_the_economy(path, date, amount):
    parameter = CountryTaxBenefitSystem().parameters.get_child(path)
    assert parameter.metadata["economy"] is False
    assert parameter.metadata["reference"]
    assert parameter(date) == amount


# FCA minimum fees for credit unions and small friendly societies, and AP.0


@pytest.mark.parametrize(
    "liabilities, expected",
    [
        (0, 109),
        (500_000, 109),  # "£0 - £0.5m": the top of a band is in it
        (500_001, 369),
        (2_000_000, 369),
        (3_000_000, 682),
    ],
)
def test_credit_union_minimum_fee(liabilities, expected):
    simulation = Simulation(
        situation={
            "firms": {
                "credit_union": {
                    "firm_is_pra_authorised": {YEAR: True},
                    "firm_is_credit_union": {YEAR: True},
                    "firm_fees_modified_eligible_liabilities": {YEAR: liabilities},
                }
            }
        }
    )
    assert values(simulation, "firm_fca_periodic_fees")[0] == pytest.approx(expected)


def test_small_friendly_society_minimum_fee():
    simulation = Simulation(
        situation={
            "firms": {
                "society": {
                    "firm_is_pra_authorised": {YEAR: True},
                    "firm_is_small_friendly_society": {YEAR: True},
                }
            }
        }
    )
    assert values(simulation, "firm_fca_periodic_fees")[0] == pytest.approx(294)


def test_ap0_is_not_charged_to_a_pra_authorised_firm():
    firm = {
        "firm_fees_funds_under_management": {YEAR: 110_000_000},
    }
    fca = Simulation(situation={"firms": {"firm": firm}})
    pra = Simulation(
        situation={"firms": {"firm": {**firm, "firm_is_pra_authorised": {YEAR: True}}}}
    )
    a7 = 100 * 4.508
    assert values(fca, "firm_fca_periodic_fees")[0] == pytest.approx(a7 * 1.10094)
    assert values(pra, "firm_fca_periodic_fees")[0] == pytest.approx(1_100 + a7)


def test_supplied_discount_can_lower_but_not_below_zero():
    def fee(other):
        simulation = Simulation(
            situation={
                "firms": {
                    "firm": {
                        "firm_is_pra_authorised": {YEAR: True},
                        "firm_fca_periodic_fees_other_blocks": {YEAR: other},
                    }
                }
            }
        )
        return values(simulation, "firm_fca_periodic_fees")[0]

    assert fee(-100) == pytest.approx(1_000)
    assert fee(-5_000) == 0


def test_future_banking_data_fee_base_and_credit_union_exclusion():
    def pra(**inputs):
        firm = {"firm_is_pra_authorised": {YEAR: True}}
        firm.update({k: {YEAR: v} for k, v in inputs.items()})
        simulation = Simulation(situation={"firms": {"firm": firm}})
        return values(simulation, "firm_pra_periodic_fees")[0]

    liabilities = 1_000_000_000
    bank = pra(firm_fees_modified_eligible_liabilities=liabilities)
    credit_union = pra(
        firm_fees_modified_eligible_liabilities=liabilities, firm_is_credit_union=True
    )
    a1 = credit_union - 600
    assert a1 > 0
    assert bank == pytest.approx(600 + a1 * 1.03094)
    # A deposit acceptor that also writes general insurance pays the fee on
    # its total periodic fees excluding the minimum.
    insurer_premiums = 10_000_000
    both = pra(
        firm_fees_modified_eligible_liabilities=liabilities,
        firm_fees_general_insurance_premiums=insurer_premiums,
    )
    insurer_only = pra(firm_fees_general_insurance_premiums=insurer_premiums)
    a3 = insurer_only - 600
    assert a3 > 0
    assert both == pytest.approx(600 + (a1 + a3) * 1.03094)
