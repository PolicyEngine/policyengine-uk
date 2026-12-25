from policyengine_uk.model_api import *
from policyengine_uk.utils.part_2_capital import (
    allocate_part_2_disregard,
    part_2_capital_income_components,
)
from policyengine_uk.utils.part_2_tax import part_2_legacy_income_tax
from policyengine_uk.utils.single_precision import STEPS, exact_pence
from policyengine_uk.utils.supplied_inputs import (
    redefines,
    replaces_definition,
    stored_as_input,
)
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_self_employment_deductions import (
    notional_deductions,
    pension_credit_self_employment_deductions,
)

# Income tax and Class 1 are worked out from 32-bit incomes, so the income left
# after them is known to about a tenth of a penny a year.
UNSETTLED_PENCE = 0.1
# 64-bit sums of a few amounts in pence stay well within this of the true sum.
ARITHMETIC_PENCE = 1e-6


def close(stored, worked_out):
    """Whether a stored amount is the one worked out, but for its rounding."""
    stored = np.asarray(stored, dtype=np.float32)
    # The step at zero is subnormal, which numpy reports as an underflow.
    with np.errstate(under="ignore"):
        return np.abs(stored - worked_out) <= STEPS * np.spacing(np.abs(stored))


def class_1_contributions(person, period):
    """Class 1, or what an entered National Insurance total leaves for it."""
    total = person("national_insurance", period)
    class_1 = add(person, period, ["ni_class_1_employee"])
    # Reg 17(10)(b) disregards contributions deducted from the income:
    # Class 1. Notional amounts replace Classes 2 and 4 (reg 17(11)), and
    # Class 3 is paid by choice and deducted from nothing.
    others = add(person, period, ["ni_class_2", "ni_class_3", "ni_class_4"])
    return where(close(total, class_1 + others), class_1, max_(0, total - others))


def assessed_income(benunit, period, parameters):
    """The couple's income in pence, in 64 bits, before it is stored.

    Also return whether the model knows every part of it exactly. It knows
    whole pence, and a trader's notional deductions, which it works out from
    whole pence. Income tax, Class 1 and other fractions of a penny carry the
    rounding of the 32-bit numbers they come from.
    """
    pc = parameters(period).gov.dwp.pension_credit
    sources = pc.guarantee_credit.income
    person = benunit.members
    is_claimant_or_partner = person("is_claimant_or_partner", period)
    known = np.ones(benunit.count, dtype=bool)

    def of_family(amount):
        nonlocal known
        pence = exact_pence(amount)
        known = known & (pence == np.rint(pence))
        return pence

    def of_couple(amount):
        nonlocal known
        pence = exact_pence(amount)
        fraction = (pence != np.rint(pence)) & is_claimant_or_partner
        known = known & ~benunit.any(fraction)
        return benunit.sum(pence * is_claimant_or_partner)

    total = 0
    for source in sources:
        if person.entity.get_variable(source).entity.is_person:
            # Nothing in the State Pension Credit Act 2002 ss. 15 to 16
            # or SPC Regs 2002 regs. 15 to 18 lets a loss on one source
            # be set against another, so a negative source, such as a
            # property loss, counts as nil.
            total += of_couple(max_(0, person(source, period)))
        else:
            total += of_family(add(benunit, period, [source]))

    # Under Schedule IV paragraph 18, DWP excepts Part II capital
    # from the actual-income disregard at any capital value.
    matched, private_pension_part_2_income, disregarded = (
        part_2_capital_income_components(person, period)
    )
    # Removing a source before matching could reassign its trust
    # income to unrelated interest when a reform counts that source.
    for source, amount in matched.items():
        if source not in sources:
            total += of_couple(amount)
    total -= of_couple(disregarded)
    if "private_pension_income" not in sources:
        total += of_couple(private_pension_part_2_income)

    # Benefit-unit sources (pension_credit_earnings, which already counts
    # only the claimant and partner, working tax credit and tariff income)
    # are counted once.
    bi = parameters(period).gov.contrib.ubi_center.basic_income
    if bi.interactions.include_in_means_tests:
        total += of_couple(person("basic_income", period))
    pension_contributions = of_couple(person("pension_contributions", period))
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
    income_tax = 100 * max_(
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
    class_1 = 100 * benunit.sum(
        class_1_contributions(person, period) * is_claimant_or_partner
    )
    # Where both are nil, the subtractions can leave a trace of rounding.
    charged = income_tax + class_1
    charged = where(charged < UNSETTLED_PENCE, 0, charged)
    known = known & (charged == 0)

    notional = person("pension_credit_self_employment_deductions", period)
    worked_out = notional_deductions(person, period, parameters)
    entered = exact_pence(notional)
    # A caller or a reform can set the deduction, and it is used as it is. It
    # can still be the ordinary amount for some people: the stored number is
    # then the same to its last digit. A caller's whole pence stay whole.
    same = notional == np.asarray(worked_out, dtype=np.float32)
    if stored_as_input(person, "pension_credit_self_employment_deductions", period):
        calculated = same & (entered != np.rint(entered))
    elif redefines(person, pension_credit_self_employment_deductions, period):
        calculated = same
    else:
        calculated = close(notional, worked_out)
    notional = where(calculated, 100 * worked_out, entered)
    # The deduction is worked out exactly from whole pence only.
    exact_sources = np.ones(person.count, dtype=bool)
    for source in ("self_employment_income", "married_couples_allowance_deduction"):
        pence = exact_pence(person(source, period))
        exact_sources = exact_sources & (pence == np.rint(pence))
    fraction = where(calculated, ~exact_sources, notional != np.rint(notional))
    fraction = fraction & is_claimant_or_partner
    known = known & ~benunit.any(fraction)

    deductions = (
        charged
        + benunit.sum(notional * is_claimant_or_partner)
        + pension_contributions * pc.income.pension_contributions_deduction
    )
    # Schedule VI earnings disregards (reg. 17(9)).
    earnings_disregard = of_family(benunit("pension_credit_earnings_disregard", period))
    return max_(0, total - deductions - earnings_disregard), known


def income_and_margin(benunit, period, parameters, *limits):
    """Income for Pension Credit in pence, in 64 bits, and how far from one of
    ``limits`` (also in pence) it can lie and still count as equal to it. An
    income that a caller enters, or a reform replaces, is used as stored."""
    if replaces_definition(benunit, pension_credit_income, period):
        return exact_pence(benunit("pension_credit_income", period)), ARITHMETIC_PENCE
    income, known = assessed_income(benunit, period, parameters)
    for limit in limits:
        known = known & (limit == np.rint(limit))
    return income, where(known, ARITHMETIC_PENCE, UNSETTLED_PENCE)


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
        "this order. Tax on separately disregarded receipts is excluded. "
        "Regulation 17(10)(b) disregards National Insurance deducted from "
        "that income, which leaves out voluntary Class 3 contributions."
    )

    def formula(benunit, period, parameters):
        income, _ = assessed_income(benunit, period, parameters)
        return income / 100
