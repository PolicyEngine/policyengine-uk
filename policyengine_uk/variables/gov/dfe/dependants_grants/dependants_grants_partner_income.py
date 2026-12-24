from policyengine_uk.model_api import *


class dependants_grants_partner_income(Variable):
    value_type = float
    entity = Person
    label = "Partner's income for the grants for dependants"
    documentation = (
        "The residual income of the person's partner, as Student Finance "
        "England counts it for Childcare Grant and the household "
        "contribution. A partner counts if the couple are married or in a "
        "civil partnership, or if the student is 25 or over. The income of a "
        "partner who is also a student counts in full. The law takes £1,130 "
        "off it if that partner holds a statutory award."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2011/1986/regulation/42",
        "https://www.practitioners.slc.co.uk/media/2156/sfe-grants-for-dependants-ay2627-v30.pdf#page=11",
    )

    def formula(person, period, parameters):
        in_couple_or_single = person("is_claimant_or_partner", period)
        income = where(
            in_couple_or_single,
            person("student_support_residual_income", period).astype("float64"),
            0,
        )
        partner_income = person.benunit.sum(income) - income
        independent_age = parameters(
            period
        ).gov.dfe.maintenance_loans.independent_student_age
        partner_counts = person.benunit("is_married", period) | (
            person("age", period) >= independent_age
        )
        return where(in_couple_or_single & partner_counts, partner_income, 0)
