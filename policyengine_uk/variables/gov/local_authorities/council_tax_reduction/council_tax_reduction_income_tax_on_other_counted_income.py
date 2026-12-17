from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax import supplied_tax_input
from policyengine_uk.utils.part_2_capital import PART_2_OTHER_SOURCES, ctr_part_2_income
from policyengine_uk.utils.part_2_tax import calculated_tax, retained_receipts
from policyengine_uk.utils.pension_credit import employed_earnings_sources
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_earnings_income_tax import (
    PRE_CHARGE_TAX,
    person_variable_with_inputs,
    tax_without_earnings,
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


def pensioner_income_tax_inputs(person, period, parameters, counted):
    """Keep the same receipts when pricing the pension disregard separately."""
    excluded = (
        employed_earnings_sources(parameters, period)
        + ["self_employment_income"]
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
    return inputs


class council_tax_reduction_income_tax_on_other_counted_income(Variable):
    value_type = float
    entity = Person
    label = "Income tax on the other income a pensioner Council Tax Reduction counts"
    documentation = (
        "The person's income tax before the winter fuel payment charge if "
        "nobody in the simulation had employed earnings (employment income "
        "and statutory sick, maternity and paternity pay), self-employment "
        "income, or the income sources this tax calculation excludes: the "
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
        "tax on a disregarded private-pension share separately. The formula "
        "leaves out the Step 7 charges of ITA 2007 s. 23 that "
        "income_tax_charges holds, the High Income Child Benefit Charge and "
        "the pension annual allowance charge: through the first, HMRC "
        "recovers Child Benefit, which the pensioner schemes do not count, "
        "and the second falls on pension contributions, so the formula "
        "treats neither as tax payable on income taken into account. This is "
        "the tax on the rest of the income the pensioner schemes count, with "
        "the uncounted income above it. The "
        "formula subtracts the calculated tax on excluded receipts and "
        "charges from tax without earnings for units with Part 2 income "
        "or a supplied assessment. Each partner's share can be negative. "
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

        # Only the applicant's and partner's earnings enter this claim.
        # Removing someone else's trade can move a Child Benefit charge
        # onto the applicant. The scheme excludes that charge.
        tax_name = "pension_credit_income_tax_without_earnings"
        actual = tax_without_earnings(person, period, parameters)
        supplied = supplied_tax_input(person, tax_name, period) is not None
        if not supplied:
            self_employed = person("self_employment_income", period) != 0
            trade = benunit.project(benunit.any(members & self_employed))
            if self_employed.any():
                actual = where(
                    trade,
                    actual,
                    tax_without_earnings(
                        person, period, parameters, employment_only=True
                    ),
                )
            wages_removed = "pension_credit_income_tax_without_employment_income"
            if supplied_tax_input(person, wages_removed, period) is not None:
                supplied = ~trade
        if supplied_tax_input(person, PRE_CHARGE_TAX, period) is not None:
            supplied = True

        sources = (
            PENSIONER_UNCOUNTED_INCOME + STEP_7_CHARGES + ["part_2_capital_income"]
        )
        has_source = members & np.logical_or.reduce(
            [person(variable, period) != 0 for variable in sources]
        )
        if not has_source.any():
            return actual
        # Keep the tax as it stands, supplied or calculated, for a unit with
        # nothing to leave out. Partners stay together for Marriage Allowance.
        recalculated = benunit.project(benunit.any(has_source))
        counted, _ = ctr_part_2_income(benunit, period)
        if counted or (recalculated & supplied).any():
            earnings = employed_earnings_sources(parameters, period) + [
                "self_employment_income"
            ]
            full = calculated_tax(
                person, period, dict.fromkeys(earnings, np.zeros(person.count))
            )

            def excluded_tax(receipts):
                inputs = pensioner_income_tax_inputs(
                    person, period, parameters, receipts
                )
                return full - calculated_tax(person, period, inputs)

            if counted:
                # Keep the means-test subtotal and retained trust receipts
                # together for both partners, only in the tagged claim.
                tagged = benunit.project(
                    benunit("council_tax_reduction_pensioner", period)
                    & benunit.any(
                        members & (person("part_2_capital_income", period) > 0)
                    )
                )
                adjusted = actual - excluded_tax(counted)
                # Calculated tax on retained receipts cannot fall below
                # zero, even if a non-claimant's trade moved a charge.
                # A supplied assessment needs both signed partner effects.
                adjusted = where(supplied, adjusted, max_(0, adjusted))
                actual = where(tagged, adjusted, actual)
                recalculated &= ~tagged
            adjust = recalculated & supplied
            if adjust.any():
                actual = where(adjust, actual - excluded_tax({}), actual)
                recalculated &= ~adjust
            if not recalculated.any():
                return actual

        ordinary = person_variable_with_inputs(
            person.simulation,
            period,
            pensioner_income_tax_inputs(person, period, parameters, {}),
            PRE_CHARGE_TAX,
        )
        return where(recalculated, ordinary, actual)
