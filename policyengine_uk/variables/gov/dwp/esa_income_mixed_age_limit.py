from calendar import isleap

from policyengine_uk.model_api import *
from policyengine_uk.utils.carried_interest import assessed_without_carried_interest
from policyengine_uk.utils.employee_ni import (
    by_employee_schedule,
    class_1_for_earnings_test,
)
from policyengine_uk.utils.legacy_means_test_tax import TAXED_BUT_NOT_COUNTED_BENEFITS
from policyengine_uk.utils.single_precision import exact_amount, whole_pence
from policyengine_uk.variables.gov.dwp.esa_exempt_work_earnings import (
    esa_pay_deductions,
)
from policyengine_uk.variables.gov.dwp.esa_income_eligible import (
    without_income_related_esa,
)
from policyengine_uk.variables.gov.dwp.legacy_benefits_home_letting_income import (
    home_letting_income,
)
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_earnings_income_tax import (
    person_variable_with_inputs,
)


def mixed_age_severe_disability_premium(family, period, parameters, claimant, partner):
    """Annual ESA premium under SI 2008/794 Schedule 4 paragraphs 6 and 11(2)."""
    p = parameters(period).gov.dwp.disability_premia
    person = family.members
    qualifies = person("receives_severe_disability_premium_qualifying_benefit", period)
    cared_for = person("is_cared_for_by_carer_benefit_recipient", period)
    # Paragraph 6(5) treats benefits suspended in hospital as paid for
    # the couple test in 6(2)(b) only. If either member needs that rule,
    # paragraph 11(2)(b)(i) limits the couple to one rate.
    hospital = person(
        "would_receive_aa_or_dla_care_but_for_hospital_stay", period
    ) | person(
        "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay",
        period,
    )
    receipt = qualifies | hospital
    both = family.any(claimant & receipt) & family.any(partner & receipt)
    couple = claimant | partner
    rates = family.sum(couple & ~cared_for)
    relies_on_hospital = family.any(couple & hospital & ~qualifies)
    couple_rates = min_(rates, where(relies_on_hospital, 1, 2))
    # Paragraph 6(3) treats only a blind partner as absent. The younger
    # claimant must actually receive a qualifying benefit under 6(2)(a).
    blind_partner = family.any(partner & ~receipt & person("is_blind", period))
    single = blind_partner & family.any(claimant & qualifies & ~cared_for)
    # Regulation 71 reads several enums. A variable keeps them encoded
    # when this runs on the branch without income-related ESA.
    eligible = ~family("esa_income_severe_disability_non_dependant", period)
    rates = where(both, couple_rates, single)
    weekly = select(
        [rates == 2, rates == 1], [p.severe_couple, p.severe_single], default=0
    )
    return eligible * weekly * WEEKS_IN_YEAR


def partner_earnings(family, period, parameters, claimant, partner):
    """Annual earnings left after Schedule 7 paragraphs 5 to 7."""
    p = parameters(period)
    esa = p.gov.dwp.ESA
    work = esa.exempt_work
    # The younger claimant has already passed the permitted-work screen.
    # Paragraph 5 disregards those earnings. Paragraph 6 uses the unused
    # part of the relevant limit, up to £20, for the partner. Its 16 × NMW
    # is not rounded up to 50p as the work test is under reg 45(9A).
    # Compare whole pennies after the division into weeks. The stored
    # result of that division can be just below an exact limit.
    net = exact_amount(family.members("esa_exempt_work_earnings", period))
    permitted = whole_pence(family.sum(net * claimant))
    lower = whole_pence(work.lower_earnings_limit)
    upper = whole_pence(
        work.higher_earnings_limit_minimum_wage_hours
        * p.gov.hmrc.minimum_wage.non_apprentice.amounts[-1]
    )
    limit = where(permitted <= lower, lower, upper)
    maximum = whole_pence(esa.income.income_disregard_couple)
    # Paragraph 7(4) supplies the full disregard where para 6 does not apply.
    disregard = where(
        (permitted > 0) & (permitted < limit),
        min_(maximum, limit - permitted),
        maximum,
    )
    return max_(0, family.sum(net * partner) - disregard / 100) * WEEKS_IN_YEAR


def other_income_deductions(person, period, parameters):
    """Schedule 8 paragraphs 1, 4 and 5, without repeating earnings deductions."""
    # Reg 99 already deducts notional tax from profit. Schedule 8 paras
    # 1, 22, 69 and 76 exclude tax on income in kind and the Scottish carers'
    # two supplements.
    excluded = (
        "self_employment_income",
        "benefits_in_kind",
        *TAXED_BUT_NOT_COUNTED_BENEFITS,
    )
    inputs = {
        source: person.empty_array()
        for source in excluded
        if (person(source, period) != 0).any()
    }
    # Social security income for tax reads reports. Use the awards counted
    # under reg 104 on this branch only (ITEPA 2003 s 660).
    for source in ("esa_contrib", "jsa_contrib"):
        award = person(source, period)
        reported = f"{source}_reported"
        if (award != person(reported, period)).any():
            inputs[reported] = award
    if inputs:
        tax = person_variable_with_inputs(
            person.simulation, period, inputs, "legacy_means_test_income_tax"
        )
    else:
        tax = person("legacy_means_test_income_tax", period)

    # Reg 96 takes PAYE, Class 1 and half of pension contributions off
    # wages. Only the balance of those deductions belongs to other income.
    statutory = add(
        person,
        period,
        [
            "statutory_sick_pay",
            "statutory_maternity_pay_received",
            "statutory_paternity_pay_received",
        ],
    )

    def balance(directors):
        pay_tax, pay_ni, pension = esa_pay_deductions(
            person, period, parameters, directors, payday_rates=True
        )
        # Schedule 8 para 4(a): use the same earnings periods on both bases.
        combined = exact_amount(person("employment_income", period)) + exact_amount(
            statutory
        )
        total_ni = class_1_for_earnings_test(
            person,
            period,
            parameters,
            combined,
            directors,
            use_entered=True,
            payday_rates=True,
        )
        extra_ni = max_(0, total_ni - pay_ni)
        available_pay = max_(0, person("employment_income", period) - pay_tax - pay_ni)
        unused_pension = max_(0, pension / 2 - available_pay)
        return max_(0, tax - pay_tax) + min_(statutory, extra_ni + unused_pension)

    return by_employee_schedule(person, period, parameters, balance)


def student_income(person, period, rules):
    """Annual maintenance grant and loan income under ESA regs 132 and 137."""
    # Assume ordinary maintenance support, no assessed contribution, covenant
    # income or postgraduate loan, and no other income used to assess support
    # (reg 141). The reported loan is the maximum available, including zero
    # when none is reported (reg 137(4) and (5)).
    grant = person("education_grants", period)
    loan = person("student_loans", period)
    expenses = rules.travel + rules.books_and_equipment
    # Reg 132(3) and (4) spread the grant over its payment period. Only a
    # student without a loan deducts expenses from the grant. Otherwise reg
    # 137(6) deducts them from the loan before the weekly disregard in (3).
    disregard = rules.loan_weeks * rules.weekly_loan_disregard
    return where(
        loan > 0,
        grant + max_(0, loan - expenses - disregard),
        max_(0, grant - expenses),
    )


def other_income(family, period, parameters, couple):
    """Annual non-earnings income of the claimant and partner (regs 83, 104–105)."""
    p = parameters(period)
    person = family.members
    # Count the receipts directly, independently of taxability and Income
    # Support. A Part 2 tag identifies the same receipt, including annuities.
    sources = [
        "state_pension",
        "private_pension_income",
        "miscellaneous_income_before_trading_allowance",
        "spousal_maintenance_income",
        "statutory_sick_pay",
        "statutory_maternity_pay_received",
        "statutory_paternity_pay_received",
        "incapacity_benefit",
        "iidb",
        "sda",
        "maternity_allowance",
        "esa_contrib",
        "jsa_contrib",
        "carers_allowance",
    ]
    if p.gov.contrib.ubi_center.basic_income.interactions.include_in_means_tests:
        sources.append("basic_income")
    receipts = add_for_members(family, period, sources, couple)
    # Schedule 8 paras 75–77. Count only the Carer's Allowance equivalent.
    receipts += family.sum(
        min_(
            person("carer_support_payment", period),
            p.gov.dwp.carers_allowance.rate * WEEKS_IN_YEAR,
        )
        * couple
    )
    limits = p.gov.dwp.ESA.income
    # Reg 83(1) and (2) count the partner's income and exclude a child's.
    receipts += family.sum(
        student_income(person, period, limits.student_income) * couple
    )
    # Schedule 8 paras 17 and 39. The data combine war disablement pensions
    # and guaranteed income payments in afcs. Apply one disregard to that sum.
    disregard = limits.war_and_widow_disregard * WEEKS_IN_YEAR
    ignored = family.empty_array()
    for source in ("afcs", "war_widows_pension", "widowed_parents_allowance"):
        amount = person(source, period)
        receipts += family.sum(amount * couple)
        ignored += family.sum(min_(amount, disregard) * couple)
    receipts -= min_(ignored, limits.family_disregard_limit * WEEKS_IN_YEAR)
    # Schedule 8 paras 19–21 and 23. One disregard per lodger family.
    receipts += home_letting_income(
        family, period, parameters, couple, pension_age=False
    )
    # Reg 94(1)(b)(iii). Annual tax credits are paid for the tax year's
    # actual number of days. ESA counts 52 weeks of Working Tax Credit.
    days = 365 + isleap(period.start.year + 1)
    receipts += family("working_tax_credit", period) * (7 * WEEKS_IN_YEAR / days)
    return receipts - family.sum(
        other_income_deductions(person, period, parameters) * couple
    )


class esa_income_mixed_age_limit(Variable):
    value_type = float
    entity = BenUnit
    label = "Income-related ESA limit for a mixed-age couple"
    documentation = (
        "The annual shortfall between the couple's ESA applicable amount and "
        "their income, before the Pension Credit bar and any part-year payment. "
        "ESA disregards the younger claimant's permitted earnings and up to "
        "£20 a week of the partner's net earnings. Schedule 7 paragraph 6 "
        "sets the partner's disregard by the claimant's category of exempt "
        "work, which the inputs don't record: the model takes regulation "
        "45(2) where the claimant earns £20 a week or less, and regulation "
        "45(4) otherwise. Where both could apply, this gives the smaller "
        "disregard. Positive miscellaneous "
        "receipts are assumed countable, including annuities. "
        "The model treats grants and loans as maintenance support and assumes "
        "the reported loan is the maximum available over 43 benefit weeks "
        "(regulations 132 and 137). The model leaves the cap off if "
        "the paid claimant has a directly entered work exemption. The work "
        "input cannot distinguish councillor earnings under regulation "
        "40(2)(a) from other exempt work. "
        "The cap starts when either member reaches their own State Pension "
        "age (so a man who reached Pension Credit age earlier is outside it "
        "until then), excludes housing costs and special cases, and has no "
        "input for transitional additions preserved by SI 2010/1907 "
        "Schedule 2 paragraph 4A."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2007/5/section/4",
        "https://www.legislation.gov.uk/ukpga/2007/5/schedule/1/paragraph/6",
        "https://www.legislation.gov.uk/uksi/2008/794/regulation/40",
        "https://www.legislation.gov.uk/uksi/2008/794/regulation/67",
        "https://www.legislation.gov.uk/uksi/2008/794/regulation/71",
        "https://www.legislation.gov.uk/uksi/2008/794/schedule/4",
        "https://www.legislation.gov.uk/uksi/2008/794/regulation/83",
        "https://www.legislation.gov.uk/uksi/2008/794/regulation/94",
        "https://www.legislation.gov.uk/uksi/2008/794/regulation/96",
        "https://www.legislation.gov.uk/uksi/2008/794/regulation/98",
        "https://www.legislation.gov.uk/uksi/2008/794/regulation/104",
        "https://www.legislation.gov.uk/uksi/2008/794/regulation/105",
        "https://www.legislation.gov.uk/uksi/2008/794/regulation/118",
        "https://www.legislation.gov.uk/uksi/2008/794/regulation/132",
        "https://www.legislation.gov.uk/uksi/2008/794/regulation/137",
        "https://www.legislation.gov.uk/uksi/2008/794/schedule/7",
        "https://www.legislation.gov.uk/uksi/2008/794/schedule/8",
        "https://www.legislation.gov.uk/uksi/2010/1907/schedule/2/paragraph/4A",
    )

    def formula(benunit, period, parameters):
        without = assessed_without_carried_interest(
            benunit, period, "esa_income_mixed_age_limit"
        )
        if without is not None:
            return without
        esa = parameters(period).gov.dwp.ESA.income
        # Schedule 4 paras 3, 5 and 11 to 13. Each component reduces the
        # pensioner premium pound for pound. The enhanced disability premium
        # cannot accompany it.
        basic = (esa.couple + esa.couple_pensioner_premium) * WEEKS_IN_YEAR
        # The severe disability premium reads a carer's Universal Credit,
        # which can depend on the ESA award through work capability.
        with without_income_related_esa(benunit, period, "esa_income_limit") as family:
            person = family.members
            couple = person("is_claimant_or_partner", period)
            pensioner = person("is_SP_age", period)
            claimant = couple & ~pensioner
            partner = couple & pensioner
            mixed = family.any(claimant) & family.any(partner)
            # A payable ESA award passports tax credits (TCA 2002 s 7(2)).
            # Calculate that award in this branch without reading ESA again.
            if parameters(period).gov.dwp.tax_credits.active:
                family.simulation.set_input(
                    "tax_credits_applicable_income", period, family.empty_array()
                )
            severe = mixed_age_severe_disability_premium(
                family, period, parameters, claimant, partner
            )
            # Working Tax Credit checks Income Support through the child
            # tax credit test. Finish its tax calculation on this branch
            # before the nested benefit calculations need it.
            if (
                family("would_claim_WTC", period).any()
                and family("would_claim_IS", period).any()
            ):
                person("legacy_means_test_deducted_income_tax", period)
                family("income_support", period)
            applicable = basic + severe + family("carer_premium", period)
            income = (
                partner_earnings(family, period, parameters, claimant, partner)
                + other_income(family, period, parameters, couple)
                + family("esa_income_tariff_income", period)
            )
            return where(mixed, max_(0, applicable - max_(0, income)), 0)
