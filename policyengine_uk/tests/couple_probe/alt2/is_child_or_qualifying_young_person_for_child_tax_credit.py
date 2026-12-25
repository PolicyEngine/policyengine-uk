from policyengine_uk.model_api import *
from policyengine_uk.utils.entered_couple_probe import is_claimant_or_entered_partner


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
    2002 s.3) are never its children or qualifying young persons, and nor is
    another member who reports a tax credit award of their own
    (receives_tax_credits_in_own_right).

    The model does not know which member of a benefit unit is whose child. A
    child of a young person with their own award still counts for the benefit
    unit's claimant, though reg. 3(1) Rule 2 gives a child to one claim only.
    Enter such a young parent and their child as a benefit unit of their own.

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
        child_or_qualifying_young_person = person(
            "is_child_for_child_tax_credit", period
        ) | person("is_qualifying_young_person_for_child_tax_credit", period)
        return (
            child_or_qualifying_young_person
            & ~is_claimant_or_entered_partner(person, period)
            & ~person("is_looked_after_child", period)
            & ~person("receives_tax_credits_in_own_right", period)
        )
