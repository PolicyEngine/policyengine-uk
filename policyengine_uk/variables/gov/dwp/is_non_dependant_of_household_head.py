from policyengine_uk.model_api import *
from policyengine_uk.variables.household.consumption.rent._site_payment import (
    liable_for_rent_or_site,
)
from policyengine_uk.variables.household.income._householder_rent import (
    hb_commercial_payer,
)


class is_non_dependant_of_household_head(Variable):
    value_type = bool
    entity = Person
    label = "Non-dependant of the families liable for the household's rent"
    documentation = (
        "Housing Benefit restores a payer as a non-dependant when supplied facts "
        "identify a resident close relative or noncommercial agreement. Universal "
        "Credit applies its separate commercial-payer test in "
        "is_uc_non_dependant_of_household_head. "
        "Whether this person lives in the household outside every family "
        "liable for its rent, regardless of which family contains the head, "
        "and is not liable for rent themselves. A known commercial lodger "
        "excluded for the head can still count for another joint tenant "
        "they live with under HB regulation 3(2)(e)(i) and (4). "
        "In a boarder's or lodger's family, only the payer and the "
        "payer's partner are liable (pays_rent_to_householder); an adult son "
        "or daughter who pays nothing is a non-dependant. The Universal "
        "Credit formulas read is_uc_non_dependant_of_household_head, which "
        "also leaves out a boarder's or lodger's child or qualifying young "
        "person (UC Regs 2013 Sch 4 para 9(2)(g)) and an adult their own "
        "family's claim counts (para 9(2)(f)). Universal Credit counts a "
        "non-dependant in one claim only "
        "(uc_non_dependants_counted). For Housing Benefit and Council Tax "
        "Reduction a non-dependant is the non-dependant of each joint "
        "occupier they normally reside with (see "
        "non_dependant_normally_resides_with): they count in each one's size "
        "criteria and their deduction is apportioned between them. Apart "
        "from a boarder's or lodger's payer and partner, "
        "the flag covers every member of a family outside those liable for "
        "the rent, children included. A non-dependant's own children are "
        "non-dependants too, but a child or qualifying young person looked "
        "after by a local authority is not (UC Sch 4 para 9(2)(g)); the "
        "size criteria apply that exclusion (see LHA_allowed_bedrooms). "
        "Carers engaged through a charity are not identified."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/9",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/3",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/3",
    )

    def formula(person, period, parameters):
        # UC Regs 2013 Sch 4 para 9(2)(d)-(f); HB Regs 2006 reg 3(2)(d)-(e)
        # and 3(4); HB (SPC) Regs 2006 reg 3.
        # A direct tenant remains liable even during a rent-free period.
        tenant = liable_for_rent_or_site(person, period)
        head_family = person.benunit("benunit_contains_household_head", period)
        # The head's family can only be non-dependants of another tenant.
        host = ~head_family | person.household.any(tenant & ~head_family)
        direct = person.benunit.any(tenant)
        liable_for_rent = person.benunit("benunit_is_liable_for_household_rent", period)
        pays_householder = hb_commercial_payer(person, period)
        return host & ~direct & ~liable_for_rent & ~pays_householder
