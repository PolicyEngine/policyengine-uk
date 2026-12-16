from policyengine_uk.model_api import *


class is_child_who_cannot_share_bedroom(Variable):
    value_type = bool
    entity = Person
    label = "Child who cannot share a bedroom (LHA size criteria)"
    documentation = (
        "The child is under 16 and receives the middle or highest care "
        "component of Disability Living Allowance or Child Disability "
        "Payment. Their disability makes it unreasonable to expect them "
        "to share a bedroom with another child. Housing Benefit and "
        "Universal Credit each apply their own start date and check "
        "whether the child would otherwise share."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/12",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/2",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/2",
        "https://www.legislation.gov.uk/uksi/2013/2828/made",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/2",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.dwp.LHA.cannot_share_bedroom.child
        # UC Regs 2013 reg 2 and HB Regs 2006 reg 2(1): a child is a person
        # under 16.
        child = person("age", period) < 16
        # UC Sch 4 para 12(6)(a); HB reg 2(1), "child who cannot share a
        # bedroom", (a).
        qualifying_benefit = add(person, period, p.benefits) > 0
        # Para 12(6)(b); reg 2(1), (b).
        cannot_share = person(
            "cannot_reasonably_share_bedroom_due_to_disability", period
        )
        return child & qualifying_benefit & cannot_share
