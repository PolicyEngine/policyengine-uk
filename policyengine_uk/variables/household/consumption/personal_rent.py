from policyengine_uk.model_api import *


class personal_rent(Variable):
    value_type = float
    entity = Person
    label = "Rent attributed to this person"
    documentation = (
        "Rent attributed to this person: the family's share of the "
        "household's rent sits on one member (below), plus anything they "
        "pay the householder as a boarder or lodger. Where no one in the "
        "head's family is liable, the household head carries any fallback "
        "share for accounting purposes. The head's family attributes its "
        "share to the household head if liable, or to its eldest liable "
        "member. In other families, the benefit unit head carries the share."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/1/paragraph/2",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/24",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/12",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/12B",
    )

    def formula(person, period, parameters):
        rent = person.household("rent", period)
        share = person.benunit("share_of_household_rent", period)
        household_head = person("is_resolved_household_head", period)
        head_family = person.benunit("benunit_contains_household_head", period)
        liable = person("is_liable_for_household_rent", period)
        use_liable_member = person.benunit.any(liable) & ~person.benunit.any(
            household_head & liable
        )
        eldest_liable = (
            person.get_rank(person.benunit, -person("age", period), condition=liable)
            == 0
        )
        head_family_holder = where(use_liable_member, eldest_liable, household_head)
        holder = where(
            head_family, head_family_holder, person("is_benunit_head", period)
        )
        # A licence or other permission to occupy is a rent payment (UC Regs
        # 2013 Sch 1 para 2(b); HB Regs 2006 reg 12(1)): boarders and lodgers
        # are liable for what they pay the householder.
        paid_to_householder = add(
            person, period, ["rent_paid_as_boarder", "rent_paid_as_lodger"]
        )
        return rent * share * holder + paid_to_householder
