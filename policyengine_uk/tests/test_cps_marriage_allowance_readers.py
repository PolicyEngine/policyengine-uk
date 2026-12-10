import ast
from collections import Counter
from pathlib import Path

import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_cps_marriage_tax_reforms import (
    EXPANDED,
    FULL_TRANSFER_ALL,
    SUPPLIED_EMPLOYEE_PENSION,
    SUPPLIED_NET_PAY,
    SUPPLIED_RELIEF_AT_SOURCE,
    changes,
    couple,
    households,
)

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


@pytest.mark.parametrize(
    "wages,trading_profit,pension",
    [(0, 0, 0), (10_000, 0, 10_000), (5_000, 15_000, 10_000)],
    ids=("property-only", "net-pay", "employee-pension-beyond-wages"),
)
def test_full_transfer_reduces_the_property_finance_cost_cap(
    wages, trading_profit, pension
):
    year = 2026
    situation = couple(
        year,
        {
            "taxable_property_income": 70_000 + pension - wages - trading_profit,
            "employment_income": wages,
            "self_employment_income": trading_profit,
            "taxable_self_employment_income": trading_profit,
            "employee_pension_contributions": pension,
            "property_finance_costs": 50_000,
            "uses_property_allowance": False,
        },
        child_age=None,
    )
    simulation = Simulation(situation=situation, reform=changes(FULL_TRANSFER_ALL))

    # The model has £70,000 left after employee relief. Adjusted total income is
    # £70,000 − £25,140 = £44,860, which caps the £50,000 of finance costs
    # and leaves £5,140 to carry forward.
    assert simulation.calculate("property_finance_costs_relieved", year).tolist() == [
        44_860,
        0,
    ]
    assert simulation.calculate(
        "property_finance_costs_carried_forward", year
    ).tolist() == [5_140, 0]
    # Step 5 tax is £37,700 × 20% + £7,160 × 40% = £10,404.
    # The reduction is £44,860 × 20% = £8,972, leaving £1,432.
    assert simulation.calculate("property_finance_cost_relief", year) == pytest.approx(
        [8_972, 0]
    )
    assert simulation.calculate("income_tax", year) == pytest.approx([1_432, 0])


def test_full_transfer_property_finance_cap_uses_supplied_positive_employee_relief():
    """With supplied pension relief, Step 3 income is £80,000 − £10,000.

    With the transfer, £70,000 − £25,140 = £44,860 caps the £50,000
    of finance costs. Step 5 tax of £10,404 minus £44,860 × 20%
    leaves £1,432.
    """
    year = 2026
    recipient = {
        **SUPPLIED_EMPLOYEE_PENSION,
        "taxable_property_income": 60_000,
        "employment_income": 5_000,
        "property_finance_costs": 50_000,
        "uses_property_allowance": False,
    }
    situation = households(
        couple(year, recipient),
        couple(year, recipient, child_age=5),
    )
    simulation = Simulation(situation=situation, reform=changes(EXPANDED))
    baseline = Simulation(situation=situation)

    assert simulation.calculate("cps_full_marriage_allowance", year) == pytest.approx(
        [12_570, 0, 0, 0, 0, 0]
    )
    for name, expected in (
        ("property_finance_costs_relieved", [44_860, 0, 0]),
        ("income_tax", [1_432, 0, 0]),
    ):
        actual = simulation.calculate(name, year)
        assert actual[:3] == pytest.approx(expected)
        assert actual[3:].tolist() == baseline.calculate(name, year)[3:].tolist()


def test_full_transfer_property_cap_preserves_supplied_net_pay_relief():
    """£80,000 less £10,000 of net pay and £25,140 of allowances caps costs.

    The £44,860 cap gives a £8,972 reduction at 20%. Step 5 tax is
    £37,700 × 20% + £7,160 × 40% = £10,404, leaving £1,432 to pay.
    """
    year = 2026
    recipient = {
        "taxable_property_income": 60_000,
        "employment_income": 20_000,
        **SUPPLIED_NET_PAY,
        "property_finance_costs": 50_000,
        "uses_property_allowance": False,
    }
    simulation = Simulation(situation=couple(year, recipient), reform=changes(EXPANDED))
    for name, expected in (
        ("cps_full_marriage_allowance", [12_570, 0, 0]),
        ("property_finance_costs_relieved", [44_860, 0, 0]),
        ("income_tax", [1_432, 0, 0]),
    ):
        assert simulation.calculate(name, year) == pytest.approx(expected)


def test_full_transfer_property_cap_keeps_supplied_basic_amount_relief_at_source():
    """Relief at source leaves Step 3 income at £80,000.

    Subtracting £25,140 of Personal Allowances caps the finance costs at
    £54,860, so the reduction is £10,972. Step 5 taxable income of £51,260
    gives £37,700 × 20% + £13,560 × 40% = £12,964. Tax is £1,992.
    """
    year = 2026
    recipient = {
        "taxable_property_income": 80_000,
        **SUPPLIED_RELIEF_AT_SOURCE,
        "property_finance_costs": 60_000,
        "uses_property_allowance": False,
    }
    simulation = Simulation(situation=couple(year, recipient), reform=changes(EXPANDED))
    for name, expected in (
        ("cps_full_marriage_allowance", [12_570, 0, 0]),
        ("property_finance_costs_relieved", [54_860, 0, 0]),
        ("income_tax", [1_992, 0, 0]),
    ):
        assert simulation.calculate(name, year) == pytest.approx(expected)


@pytest.mark.parametrize(
    "settings,expected",
    [(FULL_TRANSFER_ALL, [2_972, 1_000]), (EXPANDED, [3_234, 486])],
    ids=("covered", "uncovered"),
)
def test_pension_credit_applies_the_signed_transfer_in_notional_tax(settings, expected):
    year = 2026
    situation = couple(
        year,
        {
            "age": 67,
            "self_employment_income": 30_000,
            "taxable_self_employment_income": 30_000,
            "marriage_allowance": 1_260,
        },
        {
            "age": 67,
            "self_employment_income": 15_000,
            "taxable_self_employment_income": 15_000,
            "other_deductions": 5_000,
        },
        child_age=None,
    )
    simulation = Simulation(situation=situation, reform=changes(settings))

    # The donor has £10,000 of Step 3 income after a £5,000 deduction, so
    # transfers £2,570. Pension Credit ignores that deduction in notional
    # tax and uses £30,000 − £15,140 and £15,000 − £10,000 at 20%.
    # Uncovered, it keeps the supplied £1,260 receipt and the donor's £12,570.
    assert simulation.calculate(
        "pension_credit_self_employment_deductions", year
    ) == pytest.approx(expected)


def test_supplied_aggregate_counts_the_transfer_in_the_pension_charge_and_cgt():
    """The transfer leaves £2,840 of basic-rate band in both calculations.

    The £5,000 pension chargeable amount is taxed at 20% on £2,840 and
    40% on £2,160. The £5,000 of gains after the £3,000 exemption uses
    the same split at 18% and 24%.
    """
    year = 2026
    situation = couple(
        year,
        {
            "employment_income": 60_000,
            "pension_annual_allowance_chargeable_amount": 5_000,
            "capital_gains": 8_000,
        },
    )
    calculated = Simulation(situation=situation, reform=changes(EXPANDED))
    supplied = Simulation(situation=situation, reform=changes(EXPANDED))
    supplied.set_input("allowances", year, [12_570] * 3)
    for simulation in (calculated, supplied):
        assert simulation.calculate(
            "personal_pension_contributions_tax", year
        ) == pytest.approx([1_432, 0, 0])
        assert simulation.calculate("capital_gains_tax", year) == pytest.approx(
            [1_029.60, 0, 0]
        )
        assert simulation.calculate("income_tax", year) == pytest.approx([8_404, 0, 0])


# Exact variable-name references, including utility tables and adds lists.
# Counts catch a new reader even in a file that already reads the variable.
# Parameter paths and local variables named personal_allowance refer to other
# amounts and do not belong to this inventory.
REVIEWED_READERS = {
    "personal_allowance": {
        "allowances.py": 1,
        "council_tax_reduction_scotland_self_employment_deductions.py": 1,
        "esa_exempt_work_earnings.py": 1,
        # Personal reliefs and provenance for a supplied aggregate's debit.
        "income_tax.py": 2,
        "income_tax_allocation.py": 1,
        # A branch output, the entitlement check and the cut the elector
        # makes. The cut is the masked transferable amount, zero for covered
        # spouses, capped at the allowance.
        "makes_marriage_allowance_election.py": 3,
        "marriage_tax_reforms.py": 1,
        "supplied_inputs.py": 1,
        "unused_personal_allowance.py": 1,
    },
    "marriage_allowance": {
        "income_tax.py": 3,
        "income_tax_allocation.py": 1,
        "makes_marriage_allowance_election.py": 1,
        "marriage_allowance_tax_reduction.py": 1,
    },
    "allowances": {
        # Route the raw aggregate, check its provenance for comparisons,
        # and read it through the effective or pooled allowance amount.
        "income_tax.py": 4,
        # Four routed reads, three uses of the resulting allocation column,
        # and one rounding check of the raw aggregate and its components.
        "income_tax_allocation.py": 8,
        # A branch output and three reads that check the cut lowers the
        # elector's aggregate. The full transfer adds a transfer that is zero
        # for uncovered couples, and covered spouses have no transferable
        # amount to cut. The split reads its pooled aggregate separately.
        "makes_marriage_allowance_election.py": 4,
        # Register and route the pooled aggregate to the shared reader.
        "marriage_tax_reforms.py": 2,
        # Both calculations read the aggregate through income_tax_base.
        "savings_allowance.py": 1,
        "tax_band.py": 3,
    },
    "cps_baseline_marriage_allowance_debit": {
        "income_tax.py": 1,
        "supplied_inputs.py": 1,
    },
    "cps_restored_statutory_debit": {
        # The shared name is used by the allowance reader and all comparisons.
        "income_tax.py": 1,
    },
}


def test_personal_and_marriage_allowance_readers_have_been_classified():
    package = Path(__file__).resolve().parents[1]
    readers = {name: Counter() for name in REVIEWED_READERS}
    for directory in ("variables", "utils", "reforms"):
        for path in (package / directory).rglob("*.py"):
            code = path.read_text(encoding="utf-8")
            if any(name in code for name in readers):
                for node in ast.walk(ast.parse(code)):
                    if isinstance(node, ast.Constant) and isinstance(node.value, str):
                        if node.value in readers:
                            readers[node.value][path.name] += 1

    assert readers == REVIEWED_READERS, "Classify new readers under the CPS transfer."
