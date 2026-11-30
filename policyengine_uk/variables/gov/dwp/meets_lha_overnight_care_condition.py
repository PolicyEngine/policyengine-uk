from policyengine_uk.model_api import *
from policyengine_uk.utils.lha import is_northern_ireland_brma


class meets_lha_overnight_care_condition(Variable):
    value_type = bool
    entity = Person
    label = "Meets the LHA overnight care condition"
    documentation = (
        "Whether this person receives a qualifying disability benefit "
        "(attendance allowance or armed forces independence payment, the "
        "care component of Disability Living Allowance at the middle or "
        "highest rate, or the daily living component of Personal "
        "Independence Payment) and has non-resident carers who regularly "
        "stay overnight to care for them. This is the Universal Credit "
        "overnight care condition and the Housing Benefit 'person who "
        "requires overnight care'. The law also lists the Scottish child "
        "disability payment, adult disability payment, Scottish adult "
        "disability living allowance and pension age disability payment; "
        "the model has no variables for those, so they count only where the "
        "data records them as the DWP equivalents. Two Housing Benefit "
        "routes are not "
        "modelled: a person without a qualifying benefit whose need the "
        "local authority accepts on other evidence, and the requirement that "
        "the carers have the use of a bedroom additional to the occupiers'."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/12",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/2",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/2",
    )

    def formula(person, period, parameters):
        gov = parameters(period).gov
        # UC Regs 2013 Sch 4 para 12(3)(a); HB Regs 2006 reg 2(1), "person
        # who requires overnight care", (a)(i)-(iib).
        qualifying_benefit = where(
            is_northern_ireland_brma(person.household("brma", period)),
            add(person, period, gov.dfc.LHA.overnight_care_benefits) > 0,
            add(person, period, gov.dwp.LHA.overnight_care_benefits) > 0,
        )
        # UC para 12(3)(b)-(c); HB reg 2(1), (b).
        return qualifying_benefit & person("has_non_resident_overnight_carer", period)
