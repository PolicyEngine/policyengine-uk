from policyengine_uk.model_api import *
from policyengine_uk.utils.carried_interest import assessed_without_carried_interest
from policyengine_uk.utils.income_tax import calc_main_income_tax
from policyengine_uk.utils.legacy_means_test_tax import (
    TAXED_BUT_NOT_COUNTED_BENEFITS,
    tax_on_counted_income_from_withdrawn_allowance,
)
from policyengine_uk.utils.part_2_capital import (
    council_part_2_income,
    part_2_capital_total,
)
from policyengine_uk.utils.part_2_tax import (
    calculated_tax,
    part_2_legacy_income_tax,
    retained_receipts,
)
from policyengine_uk.utils.single_precision import exact_amount
from policyengine_uk.variables.gov.dwp.housing_benefit.applicable_income._net_earnings import (
    HB_STATUTORY_PAY,
    assessment_units,
    without_excluded_basic_income,
    legacy_applicable_income_tax,
    legacy_national_insurance,
    payroll_tax_beyond_the_estimate,
    payroll_tax_for_comparison,
)
from policyengine_uk.variables.gov.dwp.legacy_benefits_home_letting_income import (
    tax_on_disregarded_non_dependant_rent,
)


def taxable_part_2_income(person, period, counted):
    """Taxable rent, interest and dividends from the counted Part 2 receipts.

    The counted receipts take the allowances first, as in
    part_2_legacy_income_tax, so receipts the council leaves out cannot use up
    the property allowance. The choice of that allowance goes with them, because
    nobody gets both the allowance and the relief for finance costs. Someone
    with no counted rent keeps the choice they made on all their rent.
    """
    if not any((amount > 0).any() for amount in counted.values()):
        return {}
    letting = person("taxable_rent_a_room_income", period)

    def taxable(people, period):
        return {
            # Rent for letting part of the home is counted separately.
            "taxable_property_income": people("taxable_property_income", period)
            - letting,
            "taxable_savings_interest_income": people(
                "taxable_savings_interest_income", period
            ),
            "taxable_dividend_income": people("taxable_dividend_income", period),
            "uses_property_allowance": people("uses_property_allowance", period),
        }

    receipts = {
        name: amount
        for name, amount in counted.items()
        if name != "miscellaneous_income"
    }
    changes = calculated_tax(
        person, period, retained_receipts(person, period, receipts), taxable
    )
    # Person by person: someone else's counted rent must not move this choice.
    has_counted_rent = counted.get("property_income", 0) > 0
    return {
        **changes,
        "taxable_property_income": where(
            has_counted_rent, changes["taxable_property_income"], 0
        ),
        "uses_property_allowance": where(
            has_counted_rent,
            changes["uses_property_allowance"],
            person("uses_property_allowance", period),
        ),
    }


def hb_income_before_deductions(benunit, period, parameters):
    """Ordinary income before childcare/disregards and the income floor.

    Add up the amounts that the stored 32-bit numbers stand for, so that an
    income in whole pennies reaches the minimum award test unmoved."""
    # Members whose income counts: the claimant and partner (SSCBA 1992
    # s.136(1); HB Regs 2006 reg 25(1), HB (SPC) Regs 2006 reg 23(1)). "The
    # income and capital of a child or young person shall not be treated as
    # the income and capital of the claimant" (HB Regs 2006 reg 25(3)).
    # Pension-age reg 23(3) and NI regs 22(3) / 21(3) do the same.
    # Anyone else in the benefit unit does not count either.
    person = benunit.members
    members = person("is_claimant_or_partner", period)

    def add_exactly(variables):
        return add_for_members(benunit, period, variables, members, exact=True)

    # Only the claimant's and partner's income-related awards: their income is
    # the claimant's (SSCBA s.136(1); HB Regs 2006 reg 25(1)). A member outside
    # the family who has an award of their own claims in their own right.
    # Income Support already needs the claimant's or partner's own award
    # (income_support_eligible).
    # Child Benefit is disregarded (GB Sch 5 para 65; NI Sch 6 para 64).
    # Pension-age exclusions: GB reg 29(1)(j)(vi); NI reg 27(1)(h)(v).
    BENUNIT_MEANS_TESTED_BENEFITS = [
        "income_support",
        "claimant_or_partner_jsa_income",
        "claimant_or_partner_esa_income",
    ]
    # Social Fund payments including SSMG are disregarded (GB Sch 5 para 31;
    # NI Sch 6 para 32); pension-age GB reg 29(1)(j)(ix) / NI reg 27(1)(h)(viii).
    PERSONAL_BENEFITS = [
        "carers_allowance",
        # The Carer Support Payment component only: the Scottish Carer
        # Supplement is disregarded (HB Regs 2006 Sch 5 para 75; HB (SPC)
        # Regs 2006 reg 29(1)(j)(xviiha)), so scottish_carer_supplement is
        # not listed. Nor is carers_allowance_supplement (Sch 5 para 68; reg
        # 29(1)(j)(xviib)).
        "carer_support_payment",
        "esa_contrib",
        "jsa_contrib",
        "state_pension",
        "maternity_allowance",
        # Statutory sick, maternity and paternity pay are earnings: SI
        # 2006/213 reg 35(1)(i); SI 2006/214 reg 35(1)(h) and (i); NI SR
        # 2006/405 reg 32(1)(i); NI SR 2006/406 reg 33(1)(h) and (i). The
        # income tax and National Insurance deducted below include the
        # tax on them (employment_benefits, ni_class_1_income).
        *HB_STATUTORY_PAY,
        # Counted by both regimes: HB (SPC) Regs 2006 reg 29(1)(j), whose
        # exceptions touching these are the IIDB increases under SSCBA
        # ss.104-105 (head (iii)) and non-partner dependant increases (head
        # (viii)); heads (iv) and (v) cover the Sch 8 schemes for old
        # industrial injury cases. And HB Regs 2006 reg 40 with Sch 5,
        # whose para 9 attendance allowance disregard covers the
        # ss.104-105 increases (reg 2(1)). iidb is the whole reported
        # payment and cannot separate those increases.
        "iidb",
        "sda",
        "incapacity_benefit",
    ]
    INCOME_COMPONENTS = [
        "employment_income",
        "self_employment_income",
        "private_pension_income",
        "legacy_benefits_miscellaneous_income",
        # Rent for letting part of the home, less the sub-tenant disregard.
        # At working age councils treat ordinary income from capital as
        # capital (HB Regs 2006 reg 46(4), Sch 5 para 17). The separate Part 2
        # adjustment below applies HB (SPC) Regs 2006 Sch 5 paras 22 and 24.
        "housing_benefit_home_letting_income",
    ]
    bi = parameters(period).gov.contrib.ubi_center.basic_income
    # Add personal benefits, credits and total benefits to income
    benefits = add_exactly(BENUNIT_MEANS_TESTED_BENEFITS)
    income = add_exactly(INCOME_COMPONENTS)
    personal_benefits = add_exactly(PERSONAL_BENEFITS)
    credits = add_exactly(["tax_credits"])
    # Maintenance paid to the claimant or partner by a spouse, civil partner
    # or former partner is income other than earnings (HB Regs 2006 reg 40(1);
    # HB (SPC) Regs 2006 reg 29(1)(o)), less £15 a week where the family
    # includes a child or young person. Child maintenance is disregarded in
    # full (HB Regs 2006 Sch 5 para 47A) or is not listed as income (reg
    # 29(1)), so maintenance_income is not counted.
    spousal_maintenance = benunit.sum(
        max_(0, exact_amount(person("spousal_maintenance_income", period))) * members
    ) - exact_amount(benunit("housing_benefit_maintenance_disregard", period))
    # Widowed parent's allowance less £15 a week (HB Regs 2006 Sch 5 para
    # 16(b); HB (SPC) Regs 2006 Sch 5 para 7), the claimant's and partner's
    # only.
    widowed_parents_allowance = exact_amount(
        benunit("housing_benefit_widowed_parents_allowance_income", period)
    )
    pension_age = benunit("housing_benefit_pension_age_regulations_apply", period)
    # HB (SPC) Regs 2006 Sch 5 paras 22 and 24, and Northern Ireland's Sch 6
    # paras 23 and 25 (SR 2006/406), have the same £10,000 rule.
    part_2_capital = part_2_capital_total(benunit, period, members)
    counted, pension_disregard, miscellaneous_disregard = council_part_2_income(
        benunit,
        period,
        members,
        pension_age,
        part_2_capital,
        "part_2_capital_income_disregarded_for_housing_benefit",
    )
    part_2_income_adjustment = benunit.sum(
        sum(exact_amount(amount) for amount in counted.values())
        - exact_amount(pension_disregard)
    )
    increased_income = (
        income
        + personal_benefits
        + credits
        + benefits
        + spousal_maintenance
        + widowed_parents_allowance
        + part_2_income_adjustment
    )

    if bi.interactions.include_in_means_tests:
        increased_income += add_exactly(["basic_income"])
    # Reduce increased income by pension contributions and tax
    p = parameters(period).gov.dwp.housing_benefit.means_test
    pension_contributions = (
        add_exactly(["pension_contributions"]) * p.pension_contribution_deduction_rate
    )

    income_tax = hb_income_tax(
        benunit,
        period,
        parameters,
        counted,
        pension_disregard,
        miscellaneous_disregard,
        pension_age,
    )
    # Exclude voluntary Class 3 for each claimant or partner before summing.
    national_insurance = benunit.sum(
        legacy_national_insurance(person, period, exact=True) * members
    )
    tax = exact_amount(income_tax) + national_insurance
    increased_income_reduced_by_tax_and_pensions = (
        increased_income - tax - pension_contributions
    )
    tariff_income = exact_amount(benunit("housing_benefit_tariff_income", period))
    return increased_income_reduced_by_tax_and_pensions + tariff_income


@without_excluded_basic_income()
def hb_income_tax(
    benunit,
    period,
    parameters,
    counted,
    pension_disregard,
    miscellaneous_disregard,
    pension_age,
):
    person = benunit.members
    tax = use_report = None
    if pension_age.any():
        means_test = parameters(period).gov.dwp.housing_benefit.means_test
        tax, use_report = payroll_tax_for_comparison(
            person, period, parameters, means_test.pension_contribution_deduction_rate
        )
        use_report = use_report & person("is_claimant_or_partner", period)

    def deduction(units, excluded):
        return _hb_tax_deduction(
            units,
            period,
            parameters,
            counted,
            excluded,
            miscellaneous_disregard,
            pension_age,
            tax,
            use_report,
        )

    if use_report is None or not use_report.any():
        return deduction(benunit, pension_disregard)

    # Compare both taxes on the same receipts (reg 33(12), NI reg 31(11)).
    # Remove the pension share here only once, before the ordinary deduction
    # can limit its tax to what the employer has not already collected.
    car = person("benefits_in_kind", period)
    supplement = add(person, period, list(TAXED_BUT_NOT_COUNTED_BENEFITS))
    affected = benunit.any(use_report) & (
        benunit.any(use_report & ((car > 0) | (pension_disregard > 0)))
        | benunit.any(supplement > 0)
    )
    if not affected.any():
        return deduction(benunit, pension_disregard)

    # Keep the year's reliefs for the counted tax. Only the comparison
    # without earnings can recover allowances withdrawn by those earnings.
    # Other benefits and families without a report keep their own assessments.
    inputs = {}
    if (use_report & (car > 0)).any():
        inputs["benefits_in_kind"] = where(use_report, 0, car)
    if (use_report & (pension_disregard > 0)).any():
        inputs["private_pension_income"] = person(
            "private_pension_income", period
        ) - where(use_report, pension_disregard, 0)

    def on_counted_income(people, period):
        units = assessment_units(people, benunit)
        result = deduction(units, where(use_report, 0, pension_disregard))
        withdrawn = tax_on_counted_income_from_withdrawn_allowance(
            people, period, parameters
        )
        if not (use_report & (withdrawn > 0)).any():
            return result
        # ITA ss 423-425. A real shortfall can fall on the excluded
        # receipts or already be collected through PAYE. Only the balance
        # on counted income can be added to the ordinary deduction.
        excluded_tax = calc_main_income_tax(
            person,
            period,
            parameters(period).gov.hmrc.income_tax.rates,
            car + pension_disregard + supplement,
            person("gift_aid_grossed_up", period),
        )
        actual = person("income_tax_pre_charges", period) + withdrawn
        already = max_(tax, people("income_tax_pre_charges", period))
        available = max_(0, actual - excluded_tax - already)
        return result - units.sum(where(use_report, max_(0, withdrawn - available), 0))

    revised = calculated_tax(
        person,
        period,
        inputs,
        on_counted_income,
        keep_reliefs=True,
        payroll_parameters=parameters,
    )
    if affected.all():
        return revised
    return where(affected, revised, deduction(benunit, pension_disregard))


def _hb_tax_deduction(
    benunit,
    period,
    parameters,
    counted,
    pension_disregard,
    miscellaneous_disregard,
    pension_age,
    tax,
    use_report,
):
    p = parameters(period).gov.dwp.housing_benefit.means_test
    person = benunit.members
    members = person("is_claimant_or_partner", period)

    def estimated_tax(people, adjustment=0):
        # The shared tax deduction uses the ordinary income sources and counts
        # the extra tax earnings cause, before the winter fuel payment charge.
        # It keeps only the tax on Part 2 receipts the council counts. Working-
        # age rules leave out rent from non-dependants, so they leave out its
        # tax too.
        uncounted_rent_tax = where(
            pension_age,
            0,
            tax_on_disregarded_non_dependant_rent(
                benunit, period, people, housing_benefit=True
            ),
        )
        return (
            part_2_legacy_income_tax(
                benunit,
                period,
                parameters,
                people,
                counted,
                pension_disregard,
                # At pension age deduct tax only on counted income, including
                # in Northern Ireland (SR 2006/406 reg 31).
                miscellaneous_disregard * benunit.project(pension_age),
                adjustment,
                housing_benefit=True,
            )
            - uncounted_rent_tax
        )

    def counted_income_changes():
        # What this test counts of the other income of a person whose payroll
        # report covers the tax on their pay.
        # The helper applies a non-dependant's share of the head's rent, here
        # to the taxable rent and not to the tax on it.
        disregarded_rent = where(
            pension_age,
            0,
            tax_on_disregarded_non_dependant_rent(
                benunit,
                period,
                members,
                tax=person("taxable_rent_a_room_income", period),
                housing_benefit=True,
            ),
        )
        part_2 = taxable_part_2_income(person, period, counted)
        return {
            **part_2,
            "taxable_pension_income": -pension_disregard,
            "taxable_miscellaneous_income": counted.get("miscellaneous_income", 0),
            "taxable_property_income": part_2.get("taxable_property_income", 0)
            - benunit.project(disregarded_rent)
            * person("is_resolved_household_head", period),
        }

    # HB Regs 2006 Sch 5 para 1 and HB (SPC) Regs 2006 reg 33(12) disregard
    # tax on income the council takes into account.
    deducted = legacy_applicable_income_tax(
        benunit,
        period,
        parameters,
        p.pension_contribution_deduction_rate,
        statutory_pay_is_earnings=True,
        estimated_tax=estimated_tax,
        counted_income_changes=counted_income_changes,
    )
    if use_report is None or not use_report.any():
        return deducted
    beyond = payroll_tax_beyond_the_estimate(
        person, period, parameters, tax, use_report
    )
    return deducted + benunit.sum(beyond * members)


class housing_benefit_applicable_income(Variable):
    value_type = float
    entity = BenUnit
    label = "relevant income for Housing Benefit means test"
    documentation = (
        "Income taken into account in the Housing Benefit means test. It is "
        "nil for a family on Universal Credit, Income Support, income-based "
        "Jobseeker's Allowance or income-related Employment and Support "
        "Allowance (housing_benefit_on_passporting_benefit), whose whole "
        "income is disregarded, and for a pension-age family receiving a "
        "guarantee credit (the guarantee credit passport). Where the Pension "
        "Credit award is savings credit only, it is the Secretary of State's "
        "assessment of income plus the savings credit payable, less childcare "
        "charges and the earnings disregards. Otherwise it is the family's "
        "income under the Housing Benefit rules, including the separate "
        "Working Tax Credit disregard before childcare. The model counts "
        "miscellaneous income outside Part 2 capital as other income. For working-age "
        "claimants, councils treat ordinary rent, interest and dividends as "
        "capital under regulation 46(4) and Schedule 5 paragraph 17. On the "
        "pension-age general route, the formula applies Schedule 5 paragraphs "
        "22 and 24, or Schedule 6 paragraphs 23 and 25 in Northern Ireland. "
        "Both set the £10,000 limit from 2 November 2009, and the model uses "
        "it in every year. It counts reported Part 2 capital "
        "income once if the claimant's and partner's Part 2 capital totals "
        "more than £10,000, then subtracts the capped separate payment "
        "disregard for Housing Benefit. At £10,000 or less it removes the "
        "whole tagged private-pension share. Regulation 33(12) and Northern "
        "Ireland regulation 31(11) disregard tax on counted income. When "
        "estimating tax on a disregarded pension share, the model keeps "
        "full-income allowances and gives counted receipts priority. It "
        "takes the larger tax difference with and without earnings, capped "
        "at the share's tax before reductions beneath earnings. The "
        "regulations do not prescribe this order. "
        "Councils exclude Part 2 capital from the capital limit and tariff "
        "income under HB (SPC) reg 44(2), following DWP HBGM BP1 para P1.210. "
        "Rent for letting part of the home stays income after disregards. "
        "Working-age rules exclude payments from the claimant's "
        "non-dependants and the tax on those payments in the absence of "
        "earnings. Rent from other "
        "premises that councils disregard as capital also stays income, but the model "
        "cannot identify those premises. Under the general rules in Great "
        "Britain, the model can use reported payroll tax for the pay of a "
        "person with no self-employment income. At pension age, what the "
        "employer took from the pay above the model's estimate also comes off "
        "in Northern Ireland and beside self-employment income. For those "
        "reports the model removes benefits in kind and the disregarded "
        "pension share before estimating tax, keeping the year's Marriage "
        "Allowance election when leaving out Scottish carer supplements. "
        "The report is "
        "limited to "
        "their earnings after Class 1 National Insurance and the pension "
        "deduction. Their other counted income then bears the rest of the "
        "tax due on both, but no less than its tax without the pay and no "
        "more than the tax it adds on top of the pay. The regulations do not "
        "prescribe this split. Each of those taxes is worked out again on "
        "the income it covers. The couple's Marriage Allowance election stays "
        "as it is, and so does the person's choice about the property "
        "allowance, unless the council counts rent from Part 2 capital: the "
        "choice then follows that rent. A personal pension contribution "
        "counts as the taxpayer's own relief does: it lowers adjusted net "
        "income, and raises the rate limits of someone taxed above the basic "
        "rate. For a person with a report the "
        "model leaves out tax on uncounted income, and charges such as the "
        "High Income Child Benefit Charge. If the pay moves that charge from "
        "one partner to the other, the estimate for a partner without a "
        "report holds between nothing and what the couple's earnings add to it."
        " Voluntary Class 3 contributions are not deducted."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/25",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/5/paragraph/65",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/5/paragraph/31",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/23",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/29",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/33",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/22",
        "https://www.legislation.gov.uk/nisr/2009/276/regulation/3/made",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/6/paragraph/32",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/21",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/27",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/31",
        "https://www.legislation.gov.uk/nisr/2006/406/schedule/6/paragraph/25",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/5/paragraph/4",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/6/paragraph/4",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/2",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/5",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/40",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/5/paragraph/1",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/5/paragraph/21",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/5/paragraph/56",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/5/paragraph/16",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/5/paragraph/47",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/26",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/27",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/24",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/25",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/46",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/5",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/5",
    )
    definition_period = YEAR
    unit = GBP

    def formula(benunit, period, parameters):
        without = assessed_without_carried_interest(
            benunit, period, "housing_benefit_applicable_income"
        )
        if without is not None:
            return without
        income_before_deductions = hb_income_before_deductions(
            benunit, period, parameters
        )
        pension_age_regulations = benunit(
            "housing_benefit_pension_age_regulations_apply", period
        )
        disregard = benunit("housing_benefit_applicable_income_disregard", period)
        # Reg 40(2), Sch 5 para 56: this comes from WTC, separately from
        # the Sch 4 earnings disregard, before reg 27(1)(c) childcare.
        wtc_disregard = benunit("housing_benefit_wtc_disregard", period)
        childcare_element = benunit(
            "housing_benefit_applicable_income_childcare_element", period
        )
        income_under_general_rules = max_(
            0,
            income_before_deductions
            - exact_amount(disregard)
            - exact_amount(wtc_disregard)
            - exact_amount(childcare_element),
        )
        # SI 2006/214 reg 27 (NI: SR 2006/406 reg 25): where the award of
        # Pension Credit is savings credit only, the Secretary of State's
        # assessment of income is used instead, plus the savings credit. That
        # regulation is in the pension-age regulations, so it applies only
        # where they do.
        savings_credit_only = pension_age_regulations & benunit(
            "in_receipt_of_savings_credit_only", period
        )
        applicable_income = where(
            savings_credit_only,
            benunit("housing_benefit_savings_credit_only_income", period),
            income_under_general_rules,
        )
        # Guarantee Credit passport: SI 2006/214 reg 26 (NI: SR 2006/406
        # reg 24) disregards the whole of the capital and income of a
        # claimant in receipt, or whose partner is in receipt, of a
        # guarantee credit. By reg 2(5), receipt includes awards withheld
        # solely under SPC Regs 2002 reg 13 (small amounts), which the
        # model does not withhold. Entitlement without a claim is not receipt.
        passported = pension_age_regulations & benunit(
            "in_receipt_of_guarantee_credit", period
        )
        # SI 2006/213 Sch 5 para 4 (NI: SR 2006/405 Sch 6 para 4) disregards
        # "the whole of his income" where a claimant is on universal credit,
        # income support, an income-based jobseeker's allowance or an
        # income-related employment and support allowance. Para 5 does the
        # same where the claimant's partner in a joint-claim couple is on
        # income-based JSA. The model cannot tell which of the claimant and
        # partner claims Housing Benefit (a couple choose, reg 82(1)), so it
        # applies the disregard whichever of them is on the benefit. Another
        # member's own award does not count: they claim in their own right
        # (in_receipt_of_income_support_jsa_ib_or_esa_ir). There is no age
        # condition: SI 2006/213 reg 5(1)(b) (NI: SR 2006/405 reg 5(1)(b))
        # applies these regulations to a claimant over the qualifying age for
        # State Pension Credit whose partner is on one of these benefits, so a
        # mixed-age couple whose younger member is on income-related ESA or
        # Universal Credit is covered. Universal Credit is read before the
        # benefit cap (housing_benefit_on_passporting_benefit), which avoids a
        # circular dependency through the cap.
        on_passporting_benefit = benunit(
            "housing_benefit_on_passporting_benefit", period
        )
        return where(passported | on_passporting_benefit, 0, applicable_income)
