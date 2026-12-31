from policyengine_uk.model_api import *
from policyengine_uk.utils.dates import birth_day
from policyengine_uk.utils.supplied_inputs import is_supplied_input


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
        # Cases D and F cannot remove days before the 16th birthday.
        # Keep the annual award if an entered date puts that birthday
        # after 6 April. An inferred birthday must not change the age test.
        excluded = own_award & young_person & ~child
        if excluded.any():
            limit = parameters(period).gov.dwp.tax_credits.child_tax_credit.eligibility
            cutoff = (period.start.year - limit.child_age_limit) * 10000 + 406
            birth = person("date_of_birth", period)
            if (excluded & (birth > cutoff)).any() and is_supplied_input(
                person, "date_of_birth", period, birth
            ):
                own_award &= (birth == 0) | (birth_day(person, period) <= cutoff)
        return (
            (child | (young_person & ~own_award))
            & ~person("is_claimant_or_partner", period)
            & ~person("is_looked_after_child", period)
        )
