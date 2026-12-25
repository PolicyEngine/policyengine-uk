from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax import (
    CPS_RESTORED_STATUTORY_DEBIT,
    CPS_SPLIT_ELECTION,
    cps_debit_for_comparison,
)
from policyengine_uk.utils.part_2_capital import PART_2_OTHER_SOURCES, ctr_part_2_income
from policyengine_uk.utils.part_2_tax import calculated_tax, retained_receipts
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_earnings_income_tax import (
    NO_EARNINGS,
    NO_WAGES,
    PRE_CHARGE_TAX,
    assessed_tax,
    calculated_income_tax,
    earnings_sources,
    has_wages,
)

# Taxed income that council_tax_reduction_applicable_income leaves out on the
# pensioner schemes' general route: the Scottish Carer Supplement (SSI
# 2012/319 reg 27(1)(j)(xxib)), benefits in kind (no
# scheme counts a payment in kind as earnings), and income from capital:
# savings interest, other investment income, dividends and the profits of a
# property business (property_income), such as rent from a property the
# applicant doesn't live in.
#
# The pensioner means test counts reported Part 2 capital income when the
# capital totals more than £10,000 (SSI 2012/319 Sch 3 paras 21 and 22;
# SI 2012/2885 Sch 5 paras 22 and 23; WSI 2013/3029 Sch 4 paras 22 and 23).
# SI 2012/2885 Sch 1 para 17(13), WSI 2013/3029 Sch 1 para 11(13) and
# SSI 2012/319 reg 31(12) disregard tax payable on income taken into
# account. Keep only the counted Part 2 amounts in their original sources
# so that the tax calculation applies the appropriate rates and allowances.
# All English pensioner claims use the prescribed scheme in this model.
#
# ITTOIA 2005 ss 783BD–783BF use gross property receipts. Where gross
# rent is known, retained_receipts allocates it and shared expenses in
# proportion to retained profit. Rent-a-room receipts remain separate.
PENSIONER_UNCOUNTED_INCOME = [
    "scottish_carer_supplement",
    "benefits_in_kind",
    *(source for source in PART_2_OTHER_SOURCES if source != "miscellaneous_income"),
]

# The Step 7 charges of ITA 2007 s. 23 that income_tax_charges holds,
# other than the winter fuel payment charge
# (gov.hmrc.income_tax.step_7_additional_tax: the High Income Child
# Benefit Charge and the pension annual allowance charge). Neither falls
# on income the pensioner schemes count: through the first, HMRC
# recovers Child Benefit, which council_tax_reduction_applicable_income
# leaves out on the pensioner route, and the second falls on pension
# contributions.
STEP_7_CHARGES = ["income_tax_charges"]

# The reliefs that depend on a person's or a spouse's income, and the total
# income that tapers the Pension Tax Allowance. The Pension Tax Allowance
# itself is worked out again, because the tax left limits it (ITA 2007
# s. 29(2)). The last one is the Marriage Allowance reduction that the choice
# of how to share out the reliefs weighs, so that choice stays the same too.
INCOME_TESTED_RELIEFS = (
    "personal_allowance",
    "marriage_allowance",
    "total_income",
    "marriage_allowance_reduction_at_stake",
)

# The same under the CPS reforms: the Personal Allowance one spouse passes to
# the other, and the couple's choice to split their income.
CPS_INCOME_TESTED_RELIEFS = ("cps_personal_allowance_transfer", CPS_SPLIT_ELECTION)


def pensioner_assessments(benunit, period, parameters, members):
    """Choose the same residual tax base for the claim and each disregard."""
    person = benunit.members
    trade = person("self_employment_income", period) != 0
    # When only wages enter the claim, the wage deduction already leaves
    # tax without wages. Otherwise start from tax without all earnings.
    # Without household trade the two assessments coincide.
    wages_only = (
        benunit.any(members & has_wages(person, period, parameters))
        & ~benunit.any(members & trade)
        & benunit.any(person.household.any(trade))
    )
    if not wages_only.any():
        return ((NO_EARNINGS, ~wages_only),)
    return ((NO_EARNINGS, ~wages_only), (NO_WAGES, wages_only))


def step_7_charges(person, period):
    """The Step 7 charges that are not tax on income the schemes count."""
    return add(person, period, STEP_7_CHARGES)


def tax_and_reliefs(person, period):
    """Tax on all the income in a comparison, and the reliefs that income allows.

    Returns the tax, the tax without the Step 7 charges, and the reliefs to
    hold when some of the income is left out. The schemes disregard the tax
    payable on counted income. The person still has the income that a scheme
    leaves out, so leaving it out cannot give them a relief that they do not
    have.
    """
    tax = person(PRE_CHARGE_TAX, period)
    without_charges = max_(0, tax - step_7_charges(person, period))
    reliefs = {name: person(name, period) for name in INCOME_TESTED_RELIEFS}
    installed = person.simulation.tax_benefit_system.variables
    for name in CPS_INCOME_TESTED_RELIEFS:
        if name in installed:
            reliefs[name] = person(name, period)
    # Under the CPS reforms, a fixed Personal Allowance would hide the
    # statutory debit behind a supplied total of allowances. Hold it as well.
    debit = cps_debit_for_comparison(person, period)
    if debit is not None:
        reliefs[CPS_RESTORED_STATUTORY_DEBIT] = debit
    return tax, without_charges, reliefs


def tax_less_charges_left_out(benunit, period, parameters, members, tax, deduction):
    """The applicant's and partner's tax, less the Step 7 charges that the
    pensioner deduction leaves out.

    The tax on pay includes any part of a charge that the pay brings in. The
    deduction leaves out the charge they would pay without the pay, up to the
    charge they do pay.
    """
    person = benunit.members
    charges = max_(0, benunit.sum(step_7_charges(person, period) * members))
    if not ((charges > 0) & (deduction > tax - charges)).any():
        return max_(0, tax - charges)
    without_pay = calculated_income_tax(
        person,
        period,
        dict.fromkeys(
            earnings_sources(parameters, period, NO_WAGES), np.zeros(person.count)
        ),
        step_7_charges,
    )
    left_out = min_(charges, max_(0, benunit.sum(without_pay * members)))
    return max_(0, tax - left_out)


def pensioner_income_tax_inputs(
    person, period, parameters, counted, assessment, reliefs
):
    """Keep the same receipts and reliefs when pricing the pension disregard."""
    excluded = (
        earnings_sources(parameters, period, assessment)
        + PENSIONER_UNCOUNTED_INCOME
        + STEP_7_CHARGES
    )
    inputs = dict.fromkeys(excluded, np.zeros(person.count))
    inputs.update(retained_receipts(person, period, counted))
    if counted:
        # Only the trust share can be excluded. Keep the rest in its
        # original tax base, where the trading allowance can still apply.
        inputs["miscellaneous_income"] = (
            person("legacy_benefits_miscellaneous_income", period)
            + counted["miscellaneous_income"]
        )
    inputs.update(reliefs)
    return inputs


class council_tax_reduction_income_tax_on_other_counted_income(Variable):
    value_type = float
    entity = Person
    label = "Income tax on the other income a pensioner Council Tax Reduction counts"
    documentation = (
        "The person's income tax before the winter fuel payment charge if "
        "nobody had wages or trade. When the applicant and partner have "
        "wages but no trade, start from the same assessment without wages "
        "used to calculate the tax on those wages. In each case "
        "deduct the difference between calculated taxes with and without "
        "the excluded sources from the assessment for those same earnings. "
        "The excluded sources include the "
        "Scottish Carer Supplement, benefits in kind, "
        "savings interest, other investment income, dividends and the profits "
        "of a property business (property_income), with the finance-cost "
        "reduction that goes with them. On the pensioner general route, the "
        "formula retains the counted share of each Part 2 receipt in its "
        "original source above £10,000 of combined Part 2 capital. It keeps "
        "miscellaneous income outside Part 2 at any capital value. It excludes "
        "any separate disregard from those shares in matching order, then "
        "from the tagged pension. England Sch 1 para 17(13), Wales Sch 1 "
        "para 11(13) and Scotland reg 31(12) require tax on income taken "
        "into account to be disregarded. They leave the order open. By "
        "convention counted receipts use each source's allowances first. "
        "The model allocates known gross rent and shared expenses in "
        "proportion to retained property profit. "
        "The benefit unit's tax deduction removes "
        "tax on a disregarded private-pension share separately. Leaving out "
        "income cannot create any of three reliefs: the formula "
        "keeps the Personal Allowance, the Marriage Allowance and the total "
        "income that tapers the Pension Tax Allowance as they are without "
        "those earnings. Under the CPS reforms it also keeps the Personal "
        "Allowance passed between spouses and their choice to split income. "
        "The savings allowance still follows the income "
        "that is left. Nor can the tax on the rest exceed the tax without "
        "those earnings, so a finance-cost reduction that goes with the "
        "property income does not raise it. The formula "
        "leaves out the Step 7 charges of ITA 2007 s. 23 that "
        "income_tax_charges holds, the High Income Child Benefit Charge and "
        "the pension annual allowance charge: through the first, HMRC "
        "recovers Child Benefit, which the pensioner schemes do not count, "
        "and the second falls on pension contributions, so the formula "
        "treats neither as tax payable on income taken into account. This is "
        "the tax on the rest of the income the pensioner schemes count, with "
        "the uncounted income above it. Each partner's share can be negative. "
        "The deduction floors their sum at zero."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/27",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/31",
        "https://www.legislation.gov.uk/ssi/2012/319/schedule/3/paragraph/21",
        "https://www.legislation.gov.uk/ssi/2012/319/schedule/3/paragraph/22",
        "https://www.legislation.gov.uk/ssi/2012/319/schedule/4/part/2",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/16",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/17",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/37",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/5/paragraph/22",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/5/paragraph/23",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/6/part/2",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/1/paragraph/10",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/1/paragraph/11",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/1/paragraph/31",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/4/paragraph/22",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/4/paragraph/23",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/5/part/2",
    ]

    def formula(person, period, parameters):
        benunit = person.simulation.populations["benunit"]
        members = person("is_council_tax_reduction_applicant_or_partner", period)

        sources = (
            PENSIONER_UNCOUNTED_INCOME + STEP_7_CHARGES + ["part_2_capital_income"]
        )
        has_source = members & np.logical_or.reduce(
            [person(variable, period) != 0 for variable in sources]
        )
        # Removing another member's earnings can also move a Step 7
        # charge onto the applicant. Compare the whole benefit unit.
        earns = has_wages(person, period, parameters) | (
            person("self_employment_income", period) != 0
        )
        reprice = benunit.project(benunit.any(has_source | (~members & earns)))
        counted, _ = ctr_part_2_income(benunit, period)
        tagged = benunit.project(
            benunit.any(members & (person("part_2_capital_income", period) > 0))
            & benunit("council_tax_reduction_pensioner", period)
        )
        result = person.empty_array()
        for assessment, claims in pensioner_assessments(
            benunit, period, parameters, members
        ):
            rows = benunit.project(claims)
            base = assessed_tax(person, period, parameters, assessment)
            result = where(rows, base, result)
            earnings = dict.fromkeys(
                earnings_sources(parameters, period, assessment), np.zeros(person.count)
            )
            # Rebuild dependent tax bases on both sides for Part 2 receipts.
            # Other claims keep any supplied income components.
            for selected, receipts, price in (
                (tagged, counted, calculated_tax),
                (~tagged, {}, calculated_income_tax),
            ):
                adjust = rows & reprice & selected
                if not adjust.any():
                    continue
                tax, without_charges, reliefs = price(
                    person, period, earnings, tax_and_reliefs
                )
                inputs = pensioner_income_tax_inputs(
                    person, period, parameters, receipts, assessment, reliefs
                )
                remaining = min_(price(person, period, inputs), without_charges)
                result = where(adjust, base - (tax - remaining), result)
        return result
