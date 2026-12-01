from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit.childcare._relevant_childcare import (
    hb_childcare_assessment_date,
    hb_childcare_work_condition,
)


class housing_benefit_childcare_work_condition(Variable):
    value_type = bool
    entity = BenUnit
    definition_period = YEAR
    label = "Housing Benefit childcare work condition"
    documentation = (
        "Whether a lone parent works at least 16 hours or both members of a "
        "couple work at least 16 hours, including treated-as-work periods. "
        "A couple also qualifies when one member works and the other is "
        "incapacitated, a hospital inpatient or in custody. Supply average "
        "weekly paid hours under the Housing Benefit remunerative work rule "
        "and report any relevant interruption or partner exception."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/28",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/31",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/25",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/29",
    )

    def formula(benunit, period, parameters):
        date = hb_childcare_assessment_date(benunit, period)
        return hb_childcare_work_condition(benunit, period, parameters, date)
