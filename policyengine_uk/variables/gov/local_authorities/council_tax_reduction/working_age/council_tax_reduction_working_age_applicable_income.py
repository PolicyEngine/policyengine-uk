from policyengine_uk.model_api import *
from policyengine_uk.utils.legacy_means_test_tax import legacy_means_test_tax_split
from policyengine_uk.variables.gov.dwp.legacy_benefits_home_letting_income import (
    tax_on_disregarded_non_dependant_rent,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_scotland_scheme,
    is_wales_scheme,
    uses_pre_2022_scottish_ctr,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age._applicant import (
    working_age_applicant_or_partner,
    working_age_counted_tax_credits,
)
from policyengine_uk.variables.household.income._householder_rent import (
    householder_rent_facts_known,
)


def _retained_rent_tax(benunit, period, disregards_tax):
    """Rent tax on the head's counted receipts, where the scheme disregards tax
    on the income it counts (WSI 2013/3029 Sch 9 para 4; SSI 2012/303 Sch 4
    para 3)."""
    person = benunit.members
    paid = add(person, period, ["rent_paid_as_boarder", "rent_paid_as_lodger"])
    classified_payer = (
        (paid > 0)
        & person("pays_rent_to_householder", period)
        & householder_rent_facts_known(person, period)
    )
    # Keep the existing exclusion of all property tax where no payer has
    # supplied facts. Only the household head receives the payments.
    head = (
        benunit.project(disregards_tax)
        & working_age_applicant_or_partner(person, period)
        & person("is_resolved_household_head", period)
        & person.household.any(classified_payer)
    )
    if not head.any():
        return benunit.empty_array()
    # The earnings calculation leaves property tax out. Allocate the
    # actual tax, including any due because pay used up the personal allowance.
    tax = legacy_means_test_tax_split(person, period, earned_income_first=True)[
        "rent_a_room_after_reductions"
    ]
    disregarded = tax_on_disregarded_non_dependant_rent(benunit, period, head, tax=tax)
    return benunit.sum(head * tax) - disregarded


class council_tax_reduction_working_age_applicable_income(Variable):
    value_type = float
    entity = BenUnit
    label = "Working-age council tax reduction income"
    documentation = (
        "Annual income of a working-age applicant in Scotland or Wales, "
        "compared with the applicable amount. An applicant on Income Support, "
        "income-based Jobseeker's Allowance or income-related Employment and "
        "Support Allowance, and not on Universal Credit, has no income for "
        "this purpose and gets the maximum reduction. A Welsh applicant with "
        "Universal Credit counts the Secretary of State's Universal Credit "
        "income figure (earnings before the work allowance, plus Universal "
        "Credit unearned income) plus the Universal Credit award. So did a "
        "Scottish one before April 2022, with no earnings disregard, tariff "
        "income or childcare deduction of the scheme's own (SSI 2012/303 regs "
        "26, 28(1A) and 39(1A)). The model has no input for the two amounts "
        "that regulation 26 leaves out: transitional severe disability "
        "premium payments from 26 November 2019, and the £500 payment to NHS "
        "and social care workers from 25 February 2021. Everyone "
        "else counts net earnings less disregards, unearned income (in "
        "Wales, and in Scotland before April 2022, less tax on it), tariff "
        "income from capital "
        "(council_tax_reduction_tariff_income), rent for letting part of the "
        "home (council_tax_reduction_home_letting_income) where the scheme "
        "counts it and, in Scotland, the relevant Universal Credit payments, "
        "less relevant childcare charges. Where a payer supplies householder "
        "facts, a scheme that takes off tax also deducts the share of rent "
        "tax on the receipts it counts. "
        "From April 2022 Scotland also takes "
        "£15 weekly for each applicant or partner who receives Widowed "
        "Parent's Allowance from the total of unearned income, tariff income "
        "and relevant Universal Credit payments, never below nil (SSI "
        "2021/249 reg 57(4)). Wales deducts the charges from earnings after "
        "the disregards, never below zero (WSI 2013/3029 Sch 6 para "
        "20(1)(c)). Where those earnings are below the capped charges, Wales "
        "deducts the balance from the applicant family's counted Working Tax "
        "Credit and Child Tax Credit, up to their combined amount. "
        "The model interprets paragraph 20's singular credit reference as "
        "including both received credits. This uses the Interpretation Act "
        "1978 section 6(c) singular/plural default, applied to this "
        "instrument by section 23(1) unless a contrary intention appears; "
        "paragraph 20 gives no exclusive-credit priority. "
        "Charges "
        "never reduce other income. Before April 2022 Scotland had the same "
        "rule (SSI 2012/303 reg 27(1)(c) and (2)), and the model reads its "
        "singular credit the same way (Interpretation and Legislative Reform "
        "(Scotland) Act 2010 section 22). The separate Working Tax Credit "
        "disregards in Wales (#2932) and in Scotland before April 2022 (SSI "
        "2012/303 Sch 4 para 56) remain unmodelled. From April 2022 Scotland "
        "deducts the charges from the "
        "total of earned and unearned income, with or without Universal "
        "Credit (SSI 2021/249 regs 38(2) and 42(2)). Income never falls below "
        "zero."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ssi/2012/303/regulation/26/2022-03-31",
        "https://www.legislation.gov.uk/ssi/2012/303/regulation/27/2022-03-31",
        "https://www.legislation.gov.uk/ssi/2012/303/regulation/28/2022-03-31",
        "https://www.legislation.gov.uk/ssi/2012/303/regulation/39/2022-03-31",
        "https://www.legislation.gov.uk/ssi/2012/303/schedule/4/paragraph/3/2022-03-31",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/13",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/38",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/42",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/57",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/9",
        "https://www.legislation.gov.uk/wsi/2012/3144/schedule/6/paragraph/20/made",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/17",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/20",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/9/paragraph/4",
    )

    def formula(benunit, period, parameters):
        country = benunit.household("country", period)
        wales = is_wales_scheme(country)
        scotland = is_scotland_scheme(country)
        has_universal_credit = benunit(
            "council_tax_reduction_working_age_has_universal_credit", period
        )
        passported = benunit("council_tax_reduction_working_age_passported", period)
        earnings = benunit("council_tax_reduction_working_age_earned_income", period)
        award = benunit(
            "council_tax_reduction_working_age_universal_credit_award", period
        )
        # Wales, and Scotland before April 2022, share one structure. With
        # Universal Credit, income is the Secretary of State's figure plus the
        # award (WSI 2013/3029 Sch 6 para 9; SSI 2012/303 reg 26). Without it,
        # tax comes off unearned income, and childcare charges off earnings
        # and then tax credits.
        earlier_scotland = uses_pre_2022_scottish_ctr(benunit, period, parameters)
        wales_or_earlier_scotland = wales | earlier_scotland
        uses_award_income = wales_or_earlier_scotland & has_universal_credit
        own_rules_net_of_tax = wales_or_earlier_scotland & ~has_universal_credit
        # Reg 26(1)(a) takes the calculation made for the award, so the model
        # reads the family's Universal Credit earnings, which can be entered,
        # and not a sum of each person's.
        award_earnings = where(
            earlier_scotland,
            benunit("uc_earned_income_before_work_allowance", period),
            earnings,
        )
        award_income = award_earnings + benunit("uc_unearned_income", period) + award
        disregard = benunit(
            "council_tax_reduction_working_age_earnings_disregard", period
        )
        childcare = benunit(
            "council_tax_reduction_working_age_childcare_deduction", period
        )
        # Wales deducts childcare charges "from any earnings" after the
        # disregards (WSI 2013/3029 Sch 6 para 20(1)(c)). Paragraph 20(2)
        # lets the remaining charges reduce the tax credits counted for the
        # applicant's family, never maintenance or other income. SSI 2012/303
        # reg 27(1)(c) and (2) did the same in Scotland before April 2022.
        # Since then Scotland estimates earned
        # income, adds unearned income and then deducts the charges (SSI
        # 2021/249 reg 38(2) without Universal Credit, reg 42(2) with it), so
        # they can reduce unearned income too.
        earnings_after_deductions = max_(
            0, earnings - disregard - where(own_rules_net_of_tax, childcare, 0)
        )
        # Use the same credit amount as unearned income, including both
        # received credits. #2932 will supply the separate WTC disregard in
        # that shared calculation, rather than deducting disregarded credit
        # again here.
        childcare_from_tax_credits = where(
            own_rules_net_of_tax,
            min_(
                max_(0, childcare - max_(0, earnings - disregard)),
                max_(0, working_age_counted_tax_credits(benunit, period)),
            ),
            0,
        )
        unearned = benunit("council_tax_reduction_working_age_unearned_income", period)
        # Wales disregards tax on unearned income (Sch 9 para 4), as Scotland
        # did before April 2022 (SSI 2012/303 Sch 4 para 3). Since then
        # Scotland has counted unearned income gross (SSI 2021/249 reg 57).
        unearned_tax = where(
            own_rules_net_of_tax,
            min_(
                benunit(
                    "council_tax_reduction_working_age_unearned_income_tax", period
                ),
                unearned,
            ),
            0,
        )
        # Rent for letting part of the home counts without Universal Credit,
        # in Wales and in Scotland before SSI 2021/249 (whose reg 57(1) list
        # has no head for it); the Universal Credit routes take income from
        # the Secretary of State's assessment, which does not count it.
        p_scotland = parameters(
            period
        ).gov.local_authorities.scotland.council_tax_reduction.means_test
        counts_home_letting = ~has_universal_credit & (
            wales | (scotland & p_scotland.working_age_counts_home_letting_income)
        )
        home_letting = where(
            counts_home_letting,
            benunit("council_tax_reduction_home_letting_income", period),
            0,
        )
        # The unearned tax above excludes property income, so account for
        # the tax on retained home-letting income separately.
        rent_tax = _retained_rent_tax(benunit, period, own_rules_net_of_tax)
        other_unearned = add(
            benunit,
            period,
            [
                "council_tax_reduction_tariff_income",
                "council_tax_reduction_relevant_universal_credit_payments",
            ],
        )
        # From April 2022 Scotland disregards £15 weekly "from the
        # applicant's weekly unearned income" where the applicant receives
        # Widowed Parent's Allowance (reg 57(4)), so the disregard comes off
        # the reg 57 total, which includes tariff income (reg 57(1)(l), the
        # assumed yield from capital) and the relevant Universal Credit
        # payments (reg 57(1)(p)), not only the allowance.
        # council_tax_reduction_working_age_unearned_income counts the
        # allowance gross in that case. Each applicant or partner who
        # receives it gets a disregard (reg 36(1)).
        person = benunit.members
        recipients = benunit.sum(
            working_age_applicant_or_partner(person, period)
            & (person("widowed_parents_allowance", period) > 0)
        )
        widowed_parents_allowance_disregard = where(
            scotland
            & p_scotland.working_age_widowed_parents_allowance_disregard_from_unearned_income,
            min_(
                recipients
                * parameters(
                    period
                ).gov.local_authorities.council_tax_reduction.income_disregards.widowed_parents_allowance
                * WEEKS_IN_YEAR,
                max_(0, unearned + other_unearned),
            ),
            0,
        )
        own_rules_income = (
            earnings_after_deductions
            + unearned
            - unearned_tax
            + home_letting
            - min_(max_(0, home_letting), rent_tax)
            + other_unearned
            - widowed_parents_allowance_disregard
            - childcare_from_tax_credits
            - where(own_rules_net_of_tax, 0, childcare)
        )
        income = where(
            uses_award_income,
            award_income,
            own_rules_income,
        )
        return where(passported, 0, max_(0, income))
