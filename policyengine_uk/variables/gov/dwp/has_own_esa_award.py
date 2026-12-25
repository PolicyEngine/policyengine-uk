from policyengine_uk.model_api import *


class has_own_esa_award(Variable):
    value_type = bool
    entity = Person
    label = "has held an ESA award of their own"
    documentation = (
        "Whether this person has held an employment and support allowance "
        "of their own: they report contributory ESA or an income-related "
        "award. An award worked out from entered facts counts even where a "
        "pension reduces the payment to nil (has_assessed_esa_contrib_award): "
        "the person is still entitled to it and still has limited capability "
        "for work. "
        "The report records the award's history, so it counts after "
        "the abolition of income-related ESA or a Universal Credit claim has "
        "ended the award (esa_income_report_closed): the work capability "
        "assessment behind it still stands. "
        "When the family's income-related award is entered directly "
        "(esa_income) rather than reported, it is attributed to one claimant: "
        "the claimant or partner who heads the benefit unit, or else the "
        "eldest of them. The award's support component "
        "(esa_includes_support_component) and the work capability assessment "
        "behind it belong to this person."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ukpga/2007/5/section/2",
        "https://www.legislation.gov.uk/ukpga/2007/5/section/4",
    )

    def formula(person, period, parameters):
        income_related = person("esa_income_reported", period)
        own_report = (
            (person("esa_contrib", period) > 0)
            | person("has_assessed_esa_contrib_award", period)
            | (income_related > 0)
        )
        claimant = person("is_claimant_or_partner", period)
        # An income-related award with no member's report behind it was
        # entered for the family (esa_income).
        entered_for_family = (person.benunit("esa_income", period) > 0) & (
            person.benunit.sum(income_related) == 0
        )
        head_first = person("is_benunit_head", period) * 1_000 + person("age", period)
        attributed = claimant & (
            person.get_rank(person.benunit, -head_first, condition=claimant) == 0
        )
        return own_report | (entered_for_family & attributed)
