from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dhsc.healthy_start._qualifying_benefits import (
    child_on_pension_credit,
    child_on_universal_credit,
    child_tax_credit_qualifies,
    universal_credit_qualifies,
)


class healthy_start_eligible_for_pregnancy(Variable):
    label = "Has a qualifying benefit for Healthy Start in pregnancy"
    documentation = (
        "Whether a benefit would qualify this person for Healthy Start in "
        "pregnancy. The claimant and partner qualify through Universal Credit "
        "within the monthly earnings limit, any Pension Credit, Income "
        "Support, income-based Jobseeker's Allowance, income-related "
        "Employment and Support Allowance, or Child Tax Credit within the "
        "income limit and without Working Tax Credit. A partner who cannot be "
        "a joint Universal Credit claimant is not entitled to it. A young "
        "person qualifies through the same benefits if the claimant is "
        "responsible for them, and through Pension Credit only if it includes "
        "the amount for a child. Anyone else in the benefit unit, such as a "
        "grown-up daughter, qualifies only through Income Support, "
        "income-based Jobseeker's Allowance or income-related Employment and "
        "Support Allowance of their own. A person under 18 needs no "
        "qualifying benefit in pregnancy (see healthy_start_vouchers)."
    )
    value_type = bool
    entity = Person
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2005/3262/regulation/3",
        "https://www.legislation.gov.uk/nisr/2006/478/regulation/4",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.dhsc.healthy_start
        if p.basic_rate == 0:
            return person.filled_array(False)
        claimant_or_partner = person("is_claimant_or_partner", period)
        # Paragraph (3)(aa).
        universal_credit = child_on_universal_credit(person, period, p) | (
            universal_credit_qualifies(person, period, p)
            & person("is_uc_single_or_joint_claimant", period)
        )
        # Paragraph (3)(ab): any award for the claimant or partner, and one
        # with the amount for a child for a person they are responsible for.
        pension_credit = child_on_pension_credit(person, period) | (
            claimant_or_partner & (person.benunit("pension_credit", period) > 0)
        )
        # Paragraph (3)(a): the claimant and the members of their family. Only
        # Child Tax Credit needs no Working Tax Credit award here.
        family_award = (
            (person.benunit("income_support", period) > 0)
            | (person.benunit("claimant_or_partner_jsa_income", period) > 0)
            | (person.benunit("claimant_or_partner_esa_income", period) > 0)
            | child_tax_credit_qualifies(person, period, p)
        )
        in_family = claimant_or_partner | person(
            "is_child_or_young_person_for_legacy_benefits", period
        )
        own_award = (
            person("is_on_income_support", period)
            | person("is_on_income_based_jsa", period)
            | person("is_on_income_related_esa", period)
        )
        return (
            universal_credit | pension_credit | (family_award & in_family) | own_award
        )
