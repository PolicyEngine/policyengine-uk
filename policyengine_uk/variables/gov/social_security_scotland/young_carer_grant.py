from policyengine_uk.model_api import *


class young_carer_grant(Variable):
    label = "Young Carer Grant"
    documentation = (
        "One payment a year to each young carer in Scotland. The model takes "
        "the age at the middle of the year as the age when applying, which "
        "gives one grant at each age and so never more than the regulations' "
        "total. It takes care_hours as the average over the 13-week "
        "qualifying period and assumes that everyone entitled applies. It "
        "doesn't check whether someone else has had the grant for the same "
        "cared-for person in the past year."
    )
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ssi/2019/324/regulation/4",
        "https://www.legislation.gov.uk/ssi/2019/324/regulation/5",
        "https://www.legislation.gov.uk/ssi/2019/324/regulation/6",
        "https://www.legislation.gov.uk/ssi/2019/324/regulation/7",
        "https://www.legislation.gov.uk/ssi/2019/324/regulation/10",
        "https://www.legislation.gov.uk/ssi/2019/324/regulation/12",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.social_security_scotland.young_carer_grant
        if p.amount == 0:
            return 0
        country = person.household("country", period)
        age = person("age", period)
        # Treat age as at 6 October, six months into the tax year. The
        # grant opened on 21 October 2019 and the age extension on
        # 16 November 2025. Check the upper limit on those dates.
        days_to_opening = {2019: 15, 2025: 41}.get(period.start.year, 0)
        # Regulation 6: each cared-for person gets a disability benefit that
        # would qualify their carer for Carer's Allowance or carer's assistance.
        cares = (person("care_hours", period) >= p.minimum_weekly_hours) & person(
            "cares_for_severely_disabled_person", period
        )
        weeks = person("young_carer_grant_care_weeks", period)
        cares &= weeks >= p.minimum_weeks
        # An entitlement input for another person can default this flag to
        # false. Check payment and entitlement before overlap independently.
        has_carer_benefit = (
            person("is_entitled_to_carer_benefit", period)
            | (person("carers_allowance", period) > 0)
            | (person("carer_support_payment", period) > 0)
            | (person("carers_allowance_pre_overlap", period) > 0)
            | (person("carer_support_payment_pre_overlap", period) > 0)
        )
        timing = person("young_carer_grant_carer_benefit_bar", period)
        status = timing.possible_values
        has_carer_benefit = where(
            timing == status.UNKNOWN, has_carer_benefit, timing != status.CLEAR
        )
        eligible = (
            (country == country.possible_values.SCOTLAND)
            & (age >= p.minimum_age)
            & (age < p.maximum_age - days_to_opening / 365)
            & cares
            & ~has_carer_benefit
        )
        # Regulations 7 and 10. Without application order, prefer the older
        # eligible partner, breaking ties by member order.
        partner = person("is_claimant_or_partner", period)
        same = person.benunit("partners_care_for_same_severely_disabled_person", period)
        rank = person.get_rank(person.benunit, -age, condition=eligible & partner)
        return (eligible & (~partner | ~same | (rank == 0))) * p.amount
