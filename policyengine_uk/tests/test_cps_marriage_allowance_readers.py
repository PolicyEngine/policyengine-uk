import ast
from collections import Counter
from pathlib import Path

import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_cps_marriage_tax_reforms import (
    BASELINE_DEBIT,
    EXPANDED,
    FULL_TRANSFER_ALL,
    NEUTRAL,
    SUPPLIED_EMPLOYEE_PENSION,
    SUPPLIED_NET_PAY,
    SUPPLIED_RELIEF_AT_SOURCE,
    changes,
    couple,
    households,
    round_trip_baseline_aggregate,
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


@pytest.mark.parametrize(
    "child_age,covenant,tax",
    [(4, 5_000, 3_946), (5, 5_000, 3_946), (4, 0, 5_946)],
    ids=("covered", "outside-age-limit", "no-payment"),
)
def test_covenanted_payments_leave_the_property_limit_unchanged(
    child_age, covenant, tax
):
    """£80,000 less £12,570 caps costs at £67,430, giving £13,486 relief."""
    year = 2026
    landlord = {
        "taxable_property_income": 80_000,
        "property_finance_costs": 80_000,
        "covenanted_payments": covenant,
        "uses_property_allowance": False,
    }
    sim = Simulation(
        situation=couple(year, landlord, 30_000, child_age=child_age),
        reform=changes(EXPANDED),
    )
    assert sim.calculate("cps_uses_full_personal_allowance_transfer", year)[0] == (
        child_age < 5
    )
    assert sim.calculate("cps_personal_allowance_transfer", year).tolist() == [0, 0, 0]
    assert sim.calculate("property_finance_costs_relieved", year)[0] == 67_430
    assert sim.calculate("property_finance_costs_carried_forward", year)[0] == 12_570
    assert sim.calculate("income_tax", year)[0] == pytest.approx(tax)


def test_property_limit_counts_a_transfer_but_not_a_covenanted_payment():
    year = 2026
    landlord = {
        "taxable_property_income": 80_000,
        "property_finance_costs": 80_000,
        "covenanted_payments": 5_000,
        "uses_property_allowance": False,
    }
    sim = Simulation(situation=couple(year, landlord), reform=changes(EXPANDED))
    assert sim.calculate("cps_personal_allowance_transfer", year)[0] == 12_570
    assert sim.calculate("property_finance_costs_relieved", year)[0] == 80_000 - 25_140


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


@pytest.mark.parametrize(
    "costs, tax, tax_without_wages, award",
    [
        (4_000, 2_172, 172, 11_409),
        (10_000, 972, 0, 10_381),
        (16_000, 0, 0, 9_409),
    ],
)
def test_mixed_property_and_wages_reach_pension_credit(
    costs, tax, tax_without_wages, award
):
    year = 2026

    def family(wages):
        return couple(
            year,
            {
                "age": 68,
                "employment_income": wages,
                "property_income": 30_000,
                "property_finance_costs": costs,
                "uses_property_allowance": False,
            },
            {"age": 68},
            child_age=None,
            freeze=False,
        )

    sim = Simulation(situation=family(10_000), reform=changes(FULL_TRANSFER_ALL))
    no_wages = Simulation(situation=family(0), reform=changes(FULL_TRANSFER_ALL))

    # Two £12,570 allowances leave £14,860 taxable with wages and £4,860
    # without. Each liability is 20% of the excess over relievable costs.
    assert sim.calculate("cps_full_marriage_allowance", year).tolist() == [12_570, 0]
    for case, expected, limit in (
        (sim, tax, 14_860),
        (no_wages, tax_without_wages, 4_860),
    ):
        assert case.calculate("property_finance_costs_relieved", year).tolist() == [
            min(costs, limit),
            0,
        ]
        assert case.calculate(
            "income_tax_before_winter_fuel_payment_charge", year
        ).tolist() == [expected, 0]
    for name in (
        "pension_credit_income_tax_without_earnings",
        "legacy_means_test_uncounted_income_tax_without_earnings",
    ):
        assert sim.calculate(name, year).tolist() == [tax_without_wages, 0]

    # Only the extra tax on earnings reduces the couple's counted wages.
    # Their £10 weekly disregard and £363.25 weekly guarantee span 52 weeks.
    deduction = tax - tax_without_wages
    assert sim.calculate("legacy_means_test_deducted_income_tax", year).tolist() == [
        deduction,
        0,
    ]
    assert sim.calculate("pension_credit_earnings_disregard", year).tolist() == [520]
    assert sim.calculate("pension_credit_income", year).tolist() == [
        10_000 - 520 - deduction
    ]
    assert sim.calculate("minimum_guarantee", year).tolist() == [18_889]
    assert sim.calculate("guarantee_credit", year).tolist() == [award]
    assert sim.calculate("pension_credit", year).tolist() == [award]


def test_pension_credit_keeps_each_traders_profit_when_income_is_split():
    year = 2026

    def trader(profit):
        return {
            "age": 67,
            "self_employment_income": profit,
            "taxable_self_employment_income": profit,
        }

    sim = Simulation(
        situation=couple(year, trader(70_000), trader(30_000)), reform=changes(NEUTRAL)
    )
    assert sim.calculate("cps_elects_to_split_income", year).tolist() == [
        True,
        True,
        False,
    ]
    assert sim.calculate("net_income", year)[:2].tolist() == [50_000, 50_000]
    assert sim.calculate("ni_class_4_liable", year)[:2].tolist() == [False, False]
    # Each trader pays notional tax at 20% on their own profit above £12,570.
    assert sim.calculate(
        "pension_credit_self_employment_deductions", year
    ) == pytest.approx([11_486, 3_486, 0])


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


def supplied_tapered_debit(situation, settings):
    """Capture a prior cut on £124,000, using a forced diagnostic election.

    The £1,260 relinquishment exhausts the £570 remaining after taper.
    This input checks provenance, without assuming statutory eligibility.
    """
    year = 2026
    simulation, aggregate = round_trip_baseline_aggregate(
        situation,
        year,
        {"marriage_allowance_relinquished": [1_260, 0, 0]},
        settings=settings,
    )
    assert aggregate.tolist() == [0, 12_570, 12_570]
    assert simulation.calculate(BASELINE_DEBIT, year).tolist() == [570, 0, 0]
    return simulation


@pytest.mark.parametrize(
    "rent,use_allowance,profit,personal,relieved,carry,reduction,tax",
    [
        (124_000, False, 124_000, 570, 123_430, 570, 24_686, 17_146),
        (123_000, False, 123_000, 1_070, 121_930, 2_070, 24_386, 17_046),
        (123_000, True, 122_000, 1_570, 0, 0, 0, 41_032),
    ],
    ids=("matching-source", "changed-income", "property-allowance"),
)
def test_property_cap_reads_current_reliefs_with_a_supplied_aggregate(
    rent, use_allowance, profit, personal, relieved, carry, reduction, tax
):
    """The aggregate keeps the original £570 debit across changes in profit.

    At £123,000, the finance cap uses today's £1,070 Personal Allowance.
    The tax base keeps £570. This gives £41,432 before the £24,386 reduction.
    Taking £570 off profit in both calculations would give £100 too much relief.
    Choosing the property allowance instead forgoes all current finance costs.
    """
    year = 2026
    landlord = {
        "property_income": 124_000,
        "property_rental_income": 124_000,
        "property_finance_costs": 124_000,
        "uses_property_allowance": False,
    }
    sim = supplied_tapered_debit(couple(year, landlord, 30_000), EXPANDED)
    for name in ("property_income", "property_rental_income"):
        sim.set_input(name, year, [rent, 0, 0])
    sim.set_input("uses_property_allowance", year, [use_allowance, False, False])

    assert sim.calculate("taxable_property_income", year).tolist() == [profit, 0, 0]
    assert sim.calculate("adjusted_net_income", year)[0] == profit
    assert sim.calculate("personal_allowance", year)[0] == personal
    assert sim.calculate("cps_restored_statutory_debit", year)[0] == 570
    assert sim.calculate("cps_effective_allowances", year)[0] == 570
    assert sim.calculate("property_finance_costs_relieved", year)[0] == relieved
    assert sim.calculate("property_finance_costs_carried_forward", year)[0] == carry
    assert sim.calculate("property_finance_cost_relief", year)[0] == pytest.approx(
        reduction
    )
    assert sim.calculate("income_tax", year) == pytest.approx([tax, 3_486, 0])


@pytest.mark.parametrize(
    "profit,costs,split,relieved,carry,taxes",
    [
        (65_000, 40_000, True, 40_000, 0, [15_032, 18_232, 0]),
        (50_000, 124_000, True, 50_000, 74_000, [13_032, 18_232, 0]),
        (65_000, 124_000, True, 64_430, 59_570, [10_146, 18_232, 0]),
        (90_000, 124_000, False, 90_000, 34_000, [23_832, 3_486, 0]),
        (124_000, 124_000, False, 123_430, 570, [17_146, 3_486, 0]),
    ],
    ids=("costs", "profit", "split-binds", "cap-changes-choice", "all-property"),
)
def test_split_choice_reflects_the_binding_property_cap(
    profit, costs, split, relieved, carry, taxes
):
    """Hold total income at £124,000 and let the spouses choose.

    Splitting gives each £77,000. The landlord's own property profit still
    limits relief, as does £77,000 less the current £12,570 allowance.
    The £570 restored aggregate gives £23,032 gross tax. After £12,886 of
    relief the spouses pay £28,378 together when the income cap binds.
    At £65,000 profit, separate tax totals £41,832 − £13,000 + £3,486 =
    £32,318. At £90,000 profit, separate tax falls to £27,318. Using the
    £570 aggregate for the split cap would relieve £76,430 and lower
    joint tax to £25,978, reversing the choice. If all £124,000 comes
    from property, separate tax falls further to £20,632.
    """
    year = 2026
    landlord = {
        "employment_income": 124_000 - profit,
        "taxable_property_income": profit,
        "property_finance_costs": costs,
        "uses_property_allowance": False,
    }
    sim = supplied_tapered_debit(
        couple(year, landlord, 30_000), {**EXPANDED, **NEUTRAL}
    )
    assert sim.calculate("cps_elects_to_split_income", year).tolist() == [
        split,
        split,
        False,
    ]
    incomes = [77_000, 77_000, 0] if split else [124_000, 30_000, 0]
    assert sim.calculate("net_income", year).tolist() == incomes
    assert sim.calculate("adjusted_net_income", year).tolist() == incomes
    assert sim.calculate("personal_allowance", year)[0] == (12_570 if split else 570)
    assert sim.calculate("cps_pooled_allowances", year)[0] == 570
    assert sim.calculate("property_finance_costs_relieved", year)[0] == relieved
    assert sim.calculate("property_finance_costs_carried_forward", year)[0] == carry
    assert sim.calculate("property_finance_cost_relief", year)[0] == pytest.approx(
        relieved * 0.2
    )
    assert sim.calculate("income_tax", year) == pytest.approx(taxes)


def test_pension_credit_reads_current_personal_reliefs_after_profit_changes():
    """The historical tax base and the notional deduction diverge.

    At £30,000 each, the current personal reliefs give each spouse £3,486
    of notional tax. Reading the first spouse's £570 aggregate here would
    produce the £5,886 payable on their held tax base instead.
    """
    year = 2026

    def trader(profit):
        return {
            "age": 67,
            "self_employment_income": profit,
            "taxable_self_employment_income": profit,
        }

    sim = supplied_tapered_debit(
        couple(year, trader(124_000), trader(30_000)), FULL_TRANSFER_ALL
    )
    for name in ("self_employment_income", "taxable_self_employment_income"):
        sim.set_input(name, year, [30_000, 30_000, 0])
    assert sim.calculate("adjusted_net_income", year).tolist() == [30_000, 30_000, 0]
    assert sim.calculate("ni_class_4_liable", year)[:2].tolist() == [False, False]
    assert sim.calculate("personal_allowance", year)[:2].tolist() == [12_570, 12_570]
    assert sim.calculate("cps_effective_allowances", year)[:2].tolist() == [
        570,
        12_570,
    ]
    assert sim.calculate("income_tax", year) == pytest.approx([5_886, 3_486, 0])
    assert sim.calculate(
        "pension_credit_self_employment_deductions", year
    ) == pytest.approx([3_486, 3_486, 0])


# Exact variable-name references, including utility tables and adds lists.
# Counts catch a new reader even in a file that already reads the variable.
# Parameter paths and local variables named personal_allowance refer to other
# amounts and do not belong to this inventory.
REVIEWED_READERS = {
    "personal_allowance": {
        "allowances.py": 1,
        # Held at its settled value, transfers included, on a branch. In 2015-16
        # also taken off the routed aggregate, which leaves what a donor keeps.
        "gift_aid_charge.py": 2,
        # Trade profits, pensions and benefits sheltered after the transfer.
        "uc_income_tax.py": 1,
        # The allowance without earnings, held while CTR leaves out income.
        # Its tax still reads the total through the signed CPS transfer.
        "council_tax_reduction_income_tax_on_other_counted_income.py": 1,
        "council_tax_reduction_scotland_self_employment_deductions.py": 1,
        # ESA's notional tax on profit, and its tax on pay (regs 96 and 99).
        "esa_exempt_work_earnings.py": 2,
        # Personal reliefs and provenance for a supplied aggregate's debit.
        "income_tax.py": 2,
        "income_tax_allocation.py": 1,
        # A branch output, the entitlement check and the cut the elector
        # makes. The cut is the masked transferable amount, zero for covered
        # spouses, capped at the allowance.
        # Read in a branch and set again at the same value in a second one, so
        # that only the rate limits differ. A CPS transfer is added to the
        # allowances separately, the same way in both.
        "low_earners_pension_payment.py": 1,
        "makes_marriage_allowance_election.py": 3,
        "marriage_tax_reforms.py": 1,
        # Held at the person's own amount while the tax on receipts that Housing
        # Benefit doesn't count is worked out. The CPS transfer is calculated
        # again from the reduced income and added to the allowances separately.
        "part_2_tax.py": 2,
        # Whether a State Pension needed a tax return in 2015-16: the pensioner's
        # own allowance, after any Marriage Allowance they give up. The CPS
        # transfer doesn't change it.
        "student_loan_repaid_through_tax_return.py": 1,
        "supplied_inputs.py": 1,
        "unused_personal_allowance.py": 1,
    },
    "marriage_allowance": {
        # The receipt without earnings, held in the same way. The CPS tax
        # readers still leave it out for covered couples.
        "council_tax_reduction_income_tax_on_other_counted_income.py": 1,
        "income_tax.py": 3,
        "income_tax_allocation.py": 1,
        "makes_marriage_allowance_election.py": 1,
        "marriage_allowance_tax_reduction.py": 1,
        # Looks only for an entered amount, to refuse it beside a claim for
        # Married Couple's Allowance. No tax is worked out from it, and a
        # reform's own amount is not an entry.
        "married_couples_allowance_from_claim.py": 1,
        # Held at the person's own amount in the same calculation.
        "part_2_tax.py": 2,
    },
    "allowances": {
        # Route the raw aggregate, check its provenance and household,
        # and read it through the effective or pooled allowance amount. The
        # starting rate limit for savings reads it through income_tax_base.
        "income_tax.py": 6,
        # Four routed reads, three uses of the resulting allocation column, one
        # rounding check of the raw aggregate and its components, and two for the
        # 2015-16 limits: they work the raw aggregate from the amounts entered,
        # and leave out anyone whose routed aggregate differs. One more names the
        # fractions of a penny that the entries behind the aggregate lost. A
        # transfer is worked out, not entered, so it has none.
        "income_tax_allocation.py": 11,
        # Recovers the pennies of taxed income the model already holds. Where a
        # CPS transfer makes the aggregate differ from the allowances used, the
        # result isn't near that income and the held amount stays.
        "low_earners_pension_payment.py": 1,
        # A branch output and three reads that check the cut lowers the
        # elector's aggregate. The full transfer adds a transfer that is zero
        # for uncovered couples, and covered spouses have no transferable
        # amount to cut. The split reads its pooled aggregate separately.
        "makes_marriage_allowance_election.py": 4,
        # The routed aggregate, for 2015-16 only, before the reform's years.
        "gift_aid_charge.py": 1,
        # Register and route the pooled aggregate to the shared reader, and
        # name the variable among those the expanded reform replaces only in
        # its own years.
        "marriage_tax_reforms.py": 3,
        # Looks only for a supplied total, which replaces the raised allowance of
        # pensioners. A CPS transfer is no supplied total.
        "pension_tax_allowance.py": 1,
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


@pytest.mark.parametrize(
    "owner_payment,partner_payment",
    [(0, 0), (10_000, 0), (0, 10_000), (0, 30_000), (4_000, 6_000)],
    ids=("none", "owner", "partner", "over-partner-income", "both"),
)
def test_split_property_cap_ignores_which_spouse_makes_a_covenant(
    owner_payment, partner_payment
):
    """The limit uses half of £120,000 before covenants, less £12,570."""
    year = 2026
    owner = {
        "taxable_property_income": 100_000,
        "property_finance_costs": 100_000,
        "uses_property_allowance": False,
        "covenanted_payments": owner_payment,
    }
    partner = {
        "employment_income": 20_000,
        "covenanted_payments": partner_payment,
    }
    sim = Simulation(situation=couple(year, owner, partner), reform=changes(NEUTRAL))
    sim.set_input("cps_elects_to_split_income", year, [True, True, False])
    # Income splitting can use only as much relief as each spouse has income.
    pool = (100_000 - owner_payment + max(0, 20_000 - partner_payment)) / 2
    assert sim.calculate("net_income", year).tolist() == [
        pool + owner_payment,
        pool + partner_payment,
        0,
    ]
    assert sim.calculate("property_finance_costs_relieved", year)[0] == 47_430
    assert sim.calculate("property_finance_costs_carried_forward", year)[0] == 52_570
    # Step 6 cannot reduce tax below zero. The £47,430 cap stays
    # fixed, but tax before the reduction falls as the pool shrinks.
    taxable = pool - 12_570
    tax = min(taxable, 37_700) * 0.2 + max(0, taxable - 37_700) * 0.4
    assert sim.calculate("property_finance_cost_relief", year)[0] == pytest.approx(
        min(9_486, tax)
    )


@pytest.mark.parametrize(
    "deduction, amount, remaining, limit",
    [
        ("trading_loss", 15_000, 5_000, 39_930),
        ("other_deductions", 25_000, 0, 37_430),
        ("employee_pension_contributions", 20_000, 0, 37_430),
    ],
)
def test_split_property_limit_restores_only_the_usable_covenant(
    deduction, amount, remaining, limit
):
    # The partner has £5,000 or nothing left for the £10,000 covenant.
    # The limit uses (£100,000 + the amount left) / 2 less £12,570.
    year = 2026
    owner = {
        "taxable_property_income": 100_000,
        "property_finance_costs": 100_000,
        "uses_property_allowance": False,
    }
    partner = {
        "employment_income": 20_000,
        "covenanted_payments": 10_000,
        deduction: amount,
    }
    sim = Simulation(situation=couple(year, owner, partner), reform=changes(NEUTRAL))
    sim.set_input("cps_elects_to_split_income", year, [True, True, False])
    assert sim.calculate(deduction, year)[1] == amount
    assert sim.calculate("net_income", year)[0] == 50_000
    assert limit == (100_000 + remaining) / 2 - 12_570
    assert sim.calculate("property_finance_costs_relieved", year)[0] == limit
    assert sim.calculate("property_finance_costs_carried_forward", year)[0] == (
        100_000 - limit
    )


@pytest.mark.parametrize(
    "covered,supplied_personal_allowance,transfer,tax",
    [
        (True, False, 12_570, 972),
        (True, True, 10_000, 1_486),
        (False, False, 0, 3_234),
        (False, True, 0, 3_234),
    ],
    ids=(
        "covered-calculated-reliefs",
        "covered-supplied-reliefs",
        "uncovered-calculated-reliefs",
        "uncovered-supplied-reliefs",
    ),
)
def test_ctr_relief_facts_preserve_cps_transfer_and_supplied_statutory_receipt(
    covered, supplied_personal_allowance, transfer, tax
):
    """CTR retains individual relief facts while CPS routes the tax base.

    At £30,000 pension, a covered couple's £12,570 or £10,000 transfer
    leaves £4,860 or £7,430 taxable at 20%: £972 or £1,486. Their supplied
    statutory MA receipt gives no extra credit. Uncovered, £17,430 at 20%
    less the £252 statutory credit gives £3,234. The £600 interest is
    uncounted and below the Personal Savings Allowance in either case.
    """
    year = 2026
    simulation = Simulation(
        situation=couple(
            year,
            {"age": 68, "state_pension": 30_000, "savings_interest_income": 600},
            {"age": 68},
            child_age=None,
            freeze=False,
        ),
        reform=changes(FULL_TRANSFER_ALL if covered else EXPANDED),
    )
    personal = [12_570, 10_000 if supplied_personal_allowance else 12_570]
    if supplied_personal_allowance:
        simulation.set_input("personal_allowance", year, personal)
    simulation.set_input("marriage_allowance", year, [1_260, 0])

    assert simulation.calculate(
        "cps_uses_full_personal_allowance_transfer", year
    ).tolist() == [covered, covered]
    assert simulation.calculate("cps_personal_allowance_transfer", year).tolist() == [
        transfer,
        -transfer,
    ]
    assert simulation.calculate(
        "income_tax_before_winter_fuel_payment_charge", year
    ) == pytest.approx([tax, 0], abs=0.01)
    assert simulation.calculate("personal_allowance", year).tolist() == personal
    assert simulation.calculate("marriage_allowance", year).tolist() == [1_260, 0]
    original_inputs = list(simulation.input_variables)

    assert simulation.calculate(
        "council_tax_reduction_income_tax_on_other_counted_income", year
    ) == pytest.approx([tax, 0], abs=0.01)
    assert simulation.calculate("personal_allowance", year).tolist() == personal
    assert simulation.calculate("marriage_allowance", year).tolist() == [1_260, 0]
    assert simulation.input_variables == original_inputs
    assert simulation.branches == {}


def test_ctr_relief_facts_keep_the_debit_behind_supplied_allowances():
    """Holding the Personal Allowance keeps a supplied total's £570 debit.

    The first spouse has £124,000, so £570 of Personal Allowance. The supplied
    total is after a transfer took all of it, and the CPS reform restores it.
    Tax on the £123,000 pension is £37,700 x 20% + £84,730 x 40% = £41,432.
    The £1,000 of interest is uncounted and bears £500 x 40% = £200. The
    second spouse pays (£30,000 - £12,570) x 20% = £3,486.
    """
    year = 2026
    simulation = supplied_tapered_debit(
        couple(
            year,
            {
                "age": 68,
                "private_pension_income": 123_000,
                "savings_interest_income": 1_000,
            },
            {"age": 68, "private_pension_income": 30_000},
        ),
        EXPANDED,
    )
    assert simulation.calculate(
        "income_tax_before_winter_fuel_payment_charge", year
    ) == pytest.approx([41_632, 3_486, 0], abs=0.01)
    assert simulation.calculate(
        "council_tax_reduction_income_tax_on_other_counted_income", year
    ) == pytest.approx([41_432, 3_486, 0], abs=0.01)
    assert simulation.branches == {}


@pytest.mark.parametrize("supply_allowances", [False, True])
def test_ctr_keeps_the_allowance_a_spouse_with_uncounted_interest_passes_on(
    supply_allowances,
):
    """The interest uses £600 of the donor's allowance, counted or not.

    The donor passes on £12,570 - £600 = £11,970. The £30,000 pension bears
    (£30,000 - £12,570 - £11,970) x 20% = £1,092 and the interest no tax.
    """
    year = 2026
    simulation = Simulation(
        situation=couple(
            year,
            {"age": 70, "private_pension_income": 30_000},
            {"age": 70, "savings_interest_income": 600},
            child_age=None,
            freeze=False,
        ),
        reform=changes(FULL_TRANSFER_ALL),
    )
    if supply_allowances:
        simulation.set_input("allowances", year, [12_570, 12_570])
        simulation.set_input(BASELINE_DEBIT, year, [0, 0])
    assert simulation.calculate(
        "cps_personal_allowance_transfer", year
    ) == pytest.approx([11_970, -11_970])
    for name in (
        "income_tax_before_winter_fuel_payment_charge",
        "council_tax_reduction_income_tax_on_other_counted_income",
    ):
        assert simulation.calculate(name, year) == pytest.approx([1_092, 0], abs=0.01)
    assert simulation.calculate(
        "council_tax_reduction_tax_deduction", year
    ) == pytest.approx([1_092], abs=0.01)


def test_ctr_keeps_a_couples_choice_not_to_split_their_income():
    """Leaving out interest does not make a couple split their income.

    Apart, the £40,000 pension bears £27,430 x 20% = £5,486. The £18,570 of
    interest bears none: £12,570 is within the Personal Allowance, £5,000
    within the starting band and £1,000 within the savings allowance. Split,
    each spouse would pay £7,430 x 20% on £20,000 of pension and £8,285 x 20%
    on £9,285 of interest, £6,286 in all. So they don't split, and the £5,486
    on the pension is what they pay.
    """
    year = 2026
    simulation = Simulation(
        situation=couple(
            year,
            {
                "age": 70,
                "private_pension_income": 40_000,
                "would_claim_marriage_allowance": False,
            },
            {
                "age": 70,
                "savings_interest_income": 18_570,
                "would_claim_marriage_allowance": False,
            },
            child_age=None,
            freeze=False,
        ),
        reform=changes({**NEUTRAL, "marriage_neutral_it.max_child_age": 0}),
    )
    assert simulation.calculate("meets_ma_neutral_tax_conditions", year).all()
    assert not simulation.calculate("cps_elects_to_split_income", year).any()
    for name in (
        "income_tax_before_winter_fuel_payment_charge",
        "council_tax_reduction_income_tax_on_other_counted_income",
    ):
        assert simulation.calculate(name, year) == pytest.approx([5_486, 0], abs=0.01)
