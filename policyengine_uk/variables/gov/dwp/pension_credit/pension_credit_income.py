from policyengine_uk.model_api import *
from policyengine_uk.utils.carried_interest import assessed_without_carried_interest
from policyengine_uk.variables.gov.dwp.housing_benefit.applicable_income._net_earnings import (
    legacy_national_insurance,
)
from policyengine_uk.utils.part_2_capital import (
    allocate_part_2_disregard,
    part_2_capital_income_components,
)
from policyengine_uk.utils.part_2_tax import part_2_legacy_income_tax


class pension_credit_income(Variable):
    label = "Income for Pension Credit"
    entity = BenUnit
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2002/16/section/5",
        "https://www.legislation.gov.uk/ukpga/2002/16/section/15",
        "https://www.legislation.gov.uk/uksi/2002/1792/regulation/17",
    )
    documentation = (
        "Income and deductions of the claimant and partner, together with "
        "benefit-unit income sources. The formula leaves out dependants' "
        "income and deductions. It includes reported Part 2 capital income "
        "regardless of the capital's value and counts any share in private "
        "pension income once. The formula adds other matched Part 2 "
        "receipts at their gross amount, then subtracts the capped separate "
        "payment disregard. Regulation 17(10)(a) disregards tax on income "
        "taken into account. Within each source the model gives counted "
        "receipts the allowances first. The regulation does not prescribe "
        "this order. Tax on separately disregarded receipts is excluded."
    )

    def formula(benunit, period, parameters):
        return assessed_income(benunit, period, parameters)


def exact_pence(amount):
    """Recover whole pence only when they uniquely reproduce the stored value."""
    amount = np.asarray(amount)
    pence = np.rint(amount.astype(np.float64) * 100)
    matches = (pence / 100).astype(amount.dtype) == amount
    unique = np.spacing(np.abs(amount)) < 0.01
    return where(matches & unique, pence, np.nan)


def assessed_income(benunit, period, parameters, *, in_pence=False):
    """For Savings Credit, sum pence before storage. NaN means use stored income."""
    without = assessed_without_carried_interest(
        benunit, period, "pension_credit_income"
    )
    if without is None:
        pc = parameters(period).gov.dwp.pension_credit
        sources = pc.guarantee_credit.income
        person = benunit.members
        is_claimant_or_partner = person("is_claimant_or_partner", period)
        total = 0
        for source in sources:
            if person.entity.get_variable(source).entity.is_person:
                # Nothing in the State Pension Credit Act 2002 ss. 15 to 16
                # or SPC Regs 2002 regs. 15 to 18 lets a loss on one source
                # be set against another, so a negative source, such as a
                # property loss, counts as nil.
                amount = max_(0, person(source, period)) * is_claimant_or_partner
                total += benunit.sum(exact_pence(amount) if in_pence else amount)
            else:
                amount = add(benunit, period, [source])
                total += exact_pence(amount) if in_pence else amount

        # Under Schedule IV paragraph 18, DWP excepts Part II capital
        # from the actual-income disregard at any capital value.
        matched, private_pension_part_2_income, disregarded = (
            part_2_capital_income_components(person, period)
        )
        # Removing a source before matching could reassign its trust
        # income to unrelated interest when a reform counts that source.
        other_part_2_income = sum(
            amount for source, amount in matched.items() if source not in sources
        )
        amount = (other_part_2_income - disregarded) * is_claimant_or_partner
        total += benunit.sum(exact_pence(amount) if in_pence else amount)
        if "private_pension_income" not in sources:
            amount = private_pension_part_2_income * is_claimant_or_partner
            total += benunit.sum(exact_pence(amount) if in_pence else amount)

        # Benefit-unit sources (pension_credit_earnings, which already counts
        # only the claimant and partner, working tax credit and tariff income)
        # are counted once.
        bi = parameters(period).gov.contrib.ubi_center.basic_income
        if bi.interactions.include_in_means_tests:
            amount = person("basic_income", period) * is_claimant_or_partner
            total += benunit.sum(exact_pence(amount) if in_pence else amount)
        pension_contributions = benunit.sum(
            person("pension_contributions", period) * is_claimant_or_partner
        )
        # Reg 17(10)(a) disregards tax on income that DWP takes into account.
        # Reg 17(11) replaces tax and contributions on self-employed earnings
        # with notional amounts under the Computation of Earnings Regulations
        # 1996 reg 14.
        # The deduction can be negative for one person, where another
        # member's earnings move a Step 7 charge off them. The test takes the
        # counted members' sum less the tax actually payable on self-employed
        # profit, which the notional tax replaces, and floors that at nil, so
        # it never adds tax to income.
        counted, pension_disregard = allocate_part_2_disregard(matched, disregarded)
        miscellaneous_disregard = matched.get("miscellaneous_income", 0) - counted.get(
            "miscellaneous_income", 0
        )
        income_tax = max_(
            0,
            part_2_legacy_income_tax(
                benunit,
                period,
                parameters,
                is_claimant_or_partner,
                counted,
                pension_disregard,
                miscellaneous_disregard,
            )
            - benunit("pension_credit_self_employment_income_tax", period),
        )
        # Reg 17(10)(b) covers contributions deducted from income.
        # Class 3 is voluntary. Keep the original order of additions for
        # people without Class 3, including in mixed households.
        class_3 = person("ni_class_3", period)
        trader_ni = add(person, period, ["ni_class_2", "ni_class_4"])
        notional = person("pension_credit_self_employment_deductions", period)
        total_ni = legacy_national_insurance(person, period)
        contributions = where(
            class_3 == 0,
            total_ni + notional - trader_ni,
            max_(0, total_ni - trader_ni) + notional,
        )
        tax = income_tax + benunit.sum(contributions * is_claimant_or_partner)
        pen_con_deduction_rate = pc.income.pension_contributions_deduction
        deductions = tax + pension_contributions * pen_con_deduction_rate
        # Schedule VI earnings disregards (reg. 17(9)).
        earnings_disregard = benunit("pension_credit_earnings_disregard", period)
        if in_pence:
            deductions = exact_pence(deductions)
            earnings_disregard = exact_pence(earnings_disregard)
        return max_(0, total - deductions - earnings_disregard)
    return np.full_like(without, np.nan, dtype=np.float64) if in_pence else without


def capital_after_class_3_exclusion(benunit, period, applicable):
    """Keep the family's financial report when Class 3 ends a PC award.

    Positive gross reports are not generally overrides for council valuations.
    Identify the change of assessment without duplicating the entitlement
    rules: hold total NI fixed and test receipt with no Class 3 identified.
    Only the ownership information carries over, not the PC valuation.
    """
    report = benunit("benunit_reported_capital", period)
    candidates = applicable & np.isfinite(report) & (report >= 0)
    if not candidates.any():
        return candidates
    person = benunit.members
    paid = person("ni_class_3", period)
    candidates &= benunit.any((paid > 0) & person("is_claimant_or_partner", period))
    if not candidates.any():
        return candidates
    candidates &= benunit("would_claim_pc", period) & (
        benunit("pension_credit", period) == 0
    )
    if not candidates.any():
        return candidates

    simulation = benunit.simulation
    name = "pension_credit_with_total_ni"
    while name in simulation.branches or name == simulation.branch_name:
        name += "_"
    total = person("national_insurance", period)
    branch = simulation.get_branch(name)
    try:
        branch.set_input("national_insurance", period, total)
        branch.set_input("ni_class_3", period, np.zeros_like(paid))
        return candidates & (
            branch.populations["benunit"]("pension_credit", period) > 0
        )
    finally:
        simulation.branches.pop(name, None)
