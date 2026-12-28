"""Share earnings-tax counterfactuals across PC and UC housing calculations."""

import numpy as np
import pytest

from policyengine_core import periods
from policyengine_uk import Simulation
from policyengine_uk.tests.test_uc_non_dep_pension_credit import YEAR, mixed_families
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_earnings_income_tax import (
    income_tax_with_inputs_zeroed,
    person_variable_with_inputs_zeroed,
)


pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

# SPC Regs 2002 reg. 17A(2)(h) and (i) make statutory sick, maternity and
# paternity pay earnings of an employed earner, so the tax on them is tax on
# employed earnings and both counterfactuals remove them with wages.
EMPLOYED_EARNINGS = (
    "employment_income",
    "statutory_sick_pay",
    "statutory_maternity_pay_received",
    "statutory_paternity_pay_received",
)


def earnings_families():
    situation = mixed_families()
    for name, wages, profit in (
        ("tenant", 18_000, 1_000),
        ("pc_older", 1_000, 2_000),
        ("pc_younger", 0, 100),
        ("working_non_dep", 10_000, 0),
        ("renter_older", 1_000, 1_000),
        ("renter_younger", 0, 0),
    ):
        situation["people"][name]["employment_income"] = {YEAR: wages}
        situation["people"][name]["self_employment_income"] = {YEAR: profit}
    situation["people"]["pc_older"]["statutory_sick_pay"] = {YEAR: 500}
    return situation


def count_counterfactuals(monkeypatch, sim):
    variable = sim.tax_benefit_system.variables[
        "pension_credit_income_tax_without_earnings"
    ]
    namespace = variable.get_formula(YEAR).__globals__
    original = namespace["income_tax_with_inputs_zeroed"]
    calls = []

    def counted(simulation, period, variables):
        calls.append((simulation.branch_name, tuple(variables)))
        return original(simulation, period, variables)

    monkeypatch.setitem(namespace, "income_tax_with_inputs_zeroed", counted)
    return calls


@pytest.mark.parametrize("first", ["pension_credit", "household_net_income"])
def test_full_calculation_reuses_two_earnings_tax_counterfactuals(monkeypatch, first):
    sim = Simulation(situation=earnings_families())
    calls = count_counterfactuals(monkeypatch, sim)
    sim.calculate(first, YEAR)
    sim.calculate("household_net_income", YEAR)
    sim.calculate("pension_credit", YEAR)
    # Employed earnings (wages and statutory sick pay) and self-employment
    # are present. The UC housing non-dependant check shares the two
    # counterfactuals with ordinary PC.
    assert calls == [
        ("default", EMPLOYED_EARNINGS),
        ("default", EMPLOYED_EARNINGS + ("self_employment_income",)),
    ]
    assert sim.branches == {}


def test_earnings_tax_reuse_preserves_calculation_order_and_changed_inputs():
    pc_first = Simulation(situation=earnings_families())
    income_first = Simulation(situation=earnings_families())
    pc_first.calculate("pension_credit", YEAR)
    income_first.calculate("household_net_income", YEAR)
    outputs = (
        "household_net_income",
        "pension_credit",
        "pension_credit_income",
        "pension_credit_employment_income_tax",
        "pension_credit_self_employment_income_tax",
        "uc_non_dep_receives_pension_credit",
        "universal_credit",
    )
    for name in outputs:
        np.testing.assert_allclose(
            pc_first.calculate(name, YEAR),
            income_first.calculate(name, YEAR),
            atol=0.01,
            rtol=0,
        )
    wages = [18_000, 50_000, 0, 10_000, 1_000, 0]
    pc_first.set_input("employment_income", YEAR, wages)
    pc_first.drop_computed_arrays()
    changed_situation = earnings_families()
    changed_situation["people"]["pc_older"]["employment_income"] = {YEAR: 50_000}
    fresh = Simulation(situation=changed_situation)
    for name in outputs:
        np.testing.assert_allclose(
            pc_first.calculate(name, YEAR),
            fresh.calculate(name, YEAR),
            atol=0.01,
            rtol=0,
        )
    assert not pc_first.calculate("uc_non_dep_receives_pension_credit", YEAR)[1]
    assert pc_first.branches == {}


def test_unearned_income_counterfactual_preserves_qualifying_payroll_giving():
    """Zeroing pension income leaves the employee's valid donation in place."""
    year = 2024
    sim = Simulation(
        situation={
            "people": {
                "person1": {
                    "age": {year: 60},
                    "employment_income": {year: 20_000},
                    "payroll_giving": {year: 1_200},
                    "private_pension_income": {year: 1_000},
                }
            },
            "benunits": {
                "family": {
                    "members": ["person1"],
                    "is_married": {year: False},
                    "would_claim_uc": {year: False},
                }
            },
            "households": {
                "household": {
                    "members": ["person1"],
                    "country": {year: "ENGLAND"},
                    "region": {year: "LONDON"},
                }
            },
        }
    )
    # ITEPA s713 still applies because the employment remains. At the
    # 2024 basic rate, actual tax is (20000-1200+1000-12570)*20%=1446.
    np.testing.assert_allclose(
        sim.calculate("income_tax_before_winter_fuel_payment_charge", year),
        [1_446],
        atol=0.01,
        rtol=0,
    )
    tax_without_pension = income_tax_with_inputs_zeroed(
        sim, periods.period(year), ["private_pension_income"]
    )
    # Removing only pension gives (20000-1200-12570)*20%=1246. Clearing
    # payroll giving as well would incorrectly produce1486.
    np.testing.assert_allclose(tax_without_pension, [1_246], atol=0.01, rtol=0)
    assert sim.branches == {}


@pytest.mark.parametrize(
    "variables, person_mask, expected",
    [
        (EMPLOYED_EARNINGS, None, [0, 0, 0, 0, 0, 0]),
        (
            EMPLOYED_EARNINGS,
            [True, False, False, False, False, False],
            [0, 100, 0, 500, 0, 0],
        ),
        (
            ["employment_income"],
            [True, False, False, False, False, False],
            [1_200, 100, 0, 500, 0, 0],
        ),
    ],
)
def test_payroll_giving_counterfactual_respects_selected_people_and_sources(
    variables, person_mask, expected
):
    """Remove a donation only with its employee's full employment sources."""
    sim = Simulation(situation=earnings_families())
    donations = [1_200, 100, 0, 500, 0, 0]
    sim.set_input("payroll_giving", YEAR, donations)
    result = person_variable_with_inputs_zeroed(
        sim,
        periods.period(YEAR),
        variables,
        lambda person, period: person("payroll_giving", period),
        person_mask=None if person_mask is None else np.array(person_mask),
    )
    np.testing.assert_array_equal(result, expected)
    np.testing.assert_array_equal(sim.calculate("payroll_giving", YEAR), donations)
    assert sim.branches == {}
