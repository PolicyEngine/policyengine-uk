import ast
from collections import Counter
from pathlib import Path

import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_cps_marriage_tax_reforms import (
    EXPANDED,
    FULL_TRANSFER_ALL,
    changes,
    couple,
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


# Exact variable-name references, including utility tables and adds lists.
# Counts catch a new reader even in a file that already reads either variable.
# Parameter paths and local variables named personal_allowance refer to other
# amounts and do not belong to this inventory.
REVIEWED_READERS = {
    "personal_allowance": {
        "allowances.py": 1,
        "council_tax_reduction_scotland_self_employment_deductions.py": 1,
        "esa_exempt_work_earnings.py": 1,
        "income_tax.py": 1,
        "income_tax_allocation.py": 1,
        "makes_marriage_allowance_election.py": 2,
        "marriage_tax_reforms.py": 1,
        "supplied_inputs.py": 1,
        "unused_personal_allowance.py": 1,
    },
    "marriage_allowance": {
        "income_tax.py": 4,
        "income_tax_allocation.py": 1,
        "makes_marriage_allowance_election.py": 1,
        "marriage_allowance_tax_reduction.py": 1,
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
