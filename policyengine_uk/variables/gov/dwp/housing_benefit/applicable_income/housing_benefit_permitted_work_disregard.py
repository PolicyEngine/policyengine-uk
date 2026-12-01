from policyengine_uk.model_api import *


class housing_benefit_permitted_work_disregard(Variable):
    value_type = float
    entity = BenUnit
    definition_period = YEAR
    unit = GBP
    default_value = 0
    label = "Housing Benefit permitted-work earnings disregard"
    documentation = (
        "Annual permitted-work deduction before any lone-parent precedence "
        "and separate additional or accommodation amount. Qualifying statuses "
        "are contributory ESA, Incapacity Benefit, Severe Disablement Allowance "
        "or the specified earnings credits. Apply the highest exempt-work "
        "rate the person meets once the authority determines that their "
        "work is exempt. Where the first earner leaves part of the "
        "disregard unused, count a partner’s earnings up to £20 a week, or "
        "without that separate cap if the authority has also determined "
        "that the partner does exempt work. The applicable passport excludes "
        "this deduction."
        "The formula treats annual earnings and usual hours as constant and "
        "assesses all of a person’s work together. Supply the deduction "
        "directly where a decision identifies exempt work within mixed jobs "
        "or uses a different assessment period."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/4/paragraph/10A",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/4/paragraph/5A",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/5/paragraph/10A",
        "https://www.legislation.gov.uk/nisr/2006/406/schedule/5/paragraph/5A",
        "https://www.legislation.gov.uk/uksi/2008/794/regulation/45",
        "https://www.legislation.gov.uk/uksi/2013/379/regulation/39",
        "https://www.legislation.gov.uk/uksi/2009/2608/regulation/1/made",
        "https://www.legislation.gov.uk/nisr/2009/382/regulation/1/made",
    )

    def formula_2010_04_01(benunit, period, parameters):
        person = benunit.members
        member = person("is_claimant_or_partner", period)
        determined = member & person(
            "housing_benefit_permitted_work_determined", period
        )
        if not determined.any():
            return benunit.empty_array()

        pension_age = benunit("housing_benefit_pension_age_regulations_apply", period)
        passported = where(
            pension_age,
            benunit("in_receipt_of_guarantee_credit", period),
            benunit("housing_benefit_on_passporting_benefit", period),
        )
        # Historical amounts before 2015 use a supplied SDA receipt.
        sda = "sda" if period.start.year >= 2015 else "sda_reported"
        qualifying_status = (
            determined
            & ~benunit.project(passported)
            & (
                (add(person, period, ["esa_contrib", "incapacity_benefit", sda]) > 0)
                | person("housing_benefit_permitted_work_incapacity_credits", period)
            )
        )
        if not qualifying_status.any():
            return benunit.empty_array()

        p = parameters(period).gov.dwp
        rates = p.ESA.exempt_work
        partner_limit = (
            p.housing_benefit.means_test.income_disregard.permitted_work_partner_limit
        )
        higher = person("esa_exempt_work_higher_earnings_limit", period)
        weekly_earnings = person("esa_exempt_work_earnings", period)
        hours = person("esa_income_remunerative_work_hours", period)
        supervised = person("housing_benefit_permitted_work_supervised", period)
        # Paid work can have nil net earnings after the ESA deductions.
        paid = (person("employment_income", period) > 0) | (
            person("self_employment_income", period) > 0
        )
        higher_unsupervised = (hours < rates.hours_limit) & (
            (period.start.year >= 2017)
            | person("housing_benefit_permitted_work_historical_period_applies", period)
        )
        highest_rate = where(
            (weekly_earnings <= higher) & (higher_unsupervised | supervised),
            higher,
            where(
                weekly_earnings <= rates.lower_earnings_limit,
                rates.lower_earnings_limit,
                0,
            ),
        )
        exempt = determined & paid & (highest_rate > 0)
        net = person("housing_benefit_person_net_earnings", period)
        other_exempt = benunit.project(benunit.sum(net * exempt)) - net * exempt
        ordinary = member & ~exempt
        other_ordinary = benunit.project(benunit.sum(net * ordinary)) - net * ordinary
        partner_allowance = other_exempt + min_(
            other_ordinary, partner_limit * WEEKS_IN_YEAR
        )
        deduction = min_(highest_rate * WEEKS_IN_YEAR, net + partner_allowance)
        return benunit.max(deduction * (qualifying_status & exempt))
