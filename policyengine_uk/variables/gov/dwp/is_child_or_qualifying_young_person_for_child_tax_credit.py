from policyengine_uk.model_api import *
from policyengine_uk.utils.dates import birth_day
from policyengine_uk.utils.supplied_inputs import supplied_rows


class is_child_or_qualifying_young_person_for_child_tax_credit(Variable):
    """A child or qualifying young person the benefit unit is responsible for
    under the Child Tax Credit rules.

    A claimant is responsible for a child or qualifying young person who
    normally lives with them (Child Tax Credit Regulations 2002 reg. 3(1)
    Rule 1), which a claimant cannot be to themselves. No one is responsible
    for a qualifying young person who is the responsible person's partner, or
    who lives with a partner not in full-time education or approved training
    (Rule 4, Cases G and H). Nor for one who claims and is awarded child tax
    credit in their own right for a child they are responsible for (Case D),
    or who claims and receives working tax credit in their own right
    (Case F). So the benefit unit's claimant and partner (Tax Credits Act
    2002 s.3) are never its children or qualifying young persons.

    The model also leaves out every child or qualifying young person looked
    after by a local authority. That is broader than the law. Case A needs
    accommodation provided under the children's legislation with its cost
    met wholly or partly from local authority or other public funds, and
    Case B a placement for adoption with a maintenance payment. The model
    has no input for either condition.
    """

    value_type = bool
    entity = Person
    label = "Child or qualifying young person for Child Tax Credit"
    definition_period = YEAR
    reference = [
        "https://www.legislation.gov.uk/ukpga/2002/21/section/3",
        "https://www.legislation.gov.uk/ukpga/2002/21/section/8",
        "https://www.legislation.gov.uk/uksi/2002/2007/regulation/3",
        "https://www.legislation.gov.uk/uksi/2002/2007/regulation/5",
    ]

    def formula(person, period, parameters):
        # Rule 4, Cases D and F apply only to qualifying young people.
        # A positive personal report is evidence of an award in their own right.
        own_award = (person("child_tax_credit_reported", period) > 0) | (
            person("working_tax_credit_reported", period) > 0
        )
        child = person("is_child_for_child_tax_credit", period)
        young_person = person("is_qualifying_young_person_for_child_tax_credit", period)
        eligible = (
            (child | young_person)
            & ~person("is_claimant_or_partner", period)
            & ~person("is_looked_after_child", period)
        )
        excluded = eligible & own_award & ~child
        # Cases D and F cannot remove days before the 16th birthday.
        # Keep the annual award when a date or months entered for the
        # year place that birthday after 6 April. Ignore survey estimates.
        if excluded.any():
            limit = parameters(period).gov.dwp.tax_credits.child_tax_credit.eligibility
            cutoff = (period.start.year - limit.child_age_limit) * 10000 + 406
            later = excluded & (birth_day(person, period) > cutoff)
            if later.any():
                dated = later & (person("date_of_birth", period) > 0)
                if dated.any():
                    entered = supplied_rows(person, "date_of_birth", period)
                    excluded &= ~(dated & entered)
                if (later & excluded).any():
                    months = supplied_rows(person, "months_since_last_birthday", period)
                    # An age such as 16.25 also gives the birthday.
                    months = months | (person("age", period) % 1 > 0)
                    excluded &= ~(later & months)
        return eligible & ~excluded
