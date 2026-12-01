from policyengine_uk.model_api import *
from policyengine_uk.utils.lha import is_northern_ireland_brma, receives_lha_benefit


def receives_overnight_care_benefit(person, period, gov):
    """Read the overnight care benefit list for the dwelling's rental market area."""
    return where(
        is_northern_ireland_brma(person.household("brma", period)),
        receives_lha_benefit(person, period, gov.dfc.LHA.overnight_care_benefits),
        receives_lha_benefit(person, period, gov.dwp.LHA.overnight_care_benefits),
    )


class meets_lha_overnight_care_condition(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Universal Credit LHA overnight care condition"
    documentation = (
        "Whether the person receives a qualifying disability benefit and "
        "non-resident carers regularly stay overnight to provide care under "
        "arrangements made for that purpose. The model represents Attendance "
        "Allowance, Armed Forces Independence Payment, the middle or highest "
        "care component of Disability Living Allowance and the daily living "
        "component of Personal Independence Payment."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/12",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/11",
    )

    def formula(person, period, parameters):
        return receives_overnight_care_benefit(
            person, period, parameters(period).gov
        ) & person("has_non_resident_overnight_carer", period)
