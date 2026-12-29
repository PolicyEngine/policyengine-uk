from policyengine_uk.model_api import *
from policyengine_uk.utils.assessed_esa_award import assessed_award_weeks


class uc_limited_capability_for_WRA(Variable):
    value_type = bool
    entity = Person
    label = "Assessed to have limited capability for work-related activity"
    documentation = (
        "Whether this person has been assessed by the DWP as having limited "
        "capability for work and work-related activity. It defaults to "
        "is_disabled_for_benefits, which datasets derive from disability "
        "benefit receipt, ESA included. A determination of limited capability "
        "for work-related activity is what gives ESA its support component, "
        "and Universal Credit takes the ESA determination (UC Regs 2013 reg "
        "40(1)(a)(ii)). So a person whose own ESA award (has_own_esa_award), "
        "current or ended, did not include the support component "
        "(esa_includes_support_component) counts as not having it, whatever "
        "the flag. For a directly entered family award without that component, "
        "the flag alone also cannot establish the other partner's entitlement. "
        "A person "
        "still in the ESA assessment phase may yet be found to. The model does "
        "not infer it the other way from a reported award, whose support "
        "component is an assumption. An award worked out from entered facts "
        "covers the whole year. In the support group it gives this. There is then "
        "no three-month wait for the element (reg 28(5)(b)): a year that begins "
        "in the assessment phase is left to the reported award where the family "
        "claims Universal Credit. Users can set it directly."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/40",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/28",
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/19",
    )

    def formula(person, period, parameters):
        own_award = person("has_own_esa_award", period)
        esa_without_support_component = own_award & ~person(
            "esa_includes_support_component", period
        )
        # Match has_own_esa_award's attribution of a direct family entry.
        # A member's own report is evidence only about that member.
        member = person("is_claimant_or_partner", period)
        entered = (person.benunit("esa_income", period) > 0) & (
            person.benunit.sum(person("esa_income_reported", period)) == 0
        )
        partner_without_support = (
            member
            & ~own_award
            & entered
            & person.benunit.any(member & esa_without_support_component)
        )
        support, _, _ = assessed_award_weeks(person, period)
        return (
            person("is_disabled_for_benefits", period)
            & ~esa_without_support_component
            & ~partner_without_support
        ) | (support > 0)
