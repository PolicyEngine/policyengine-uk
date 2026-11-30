from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit.childcare._relevant_childcare import (
    hb_childcare_assessment_date,
    hb_childcare_children,
)


class num_relevant_children_for_housing_benefit_childcare(Variable):
    value_type = int
    entity = BenUnit
    label = "Children eligible for Housing Benefit childcare charges"
    documentation = (
        "Number of children who meet the family, age and disability tests at "
        "the childcare assessment date. Where spending identifies each child, "
        "the deduction counts the children with positive qualifying charges."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/27",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/28",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/31",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/25",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/29",
    )

    def formula(benunit, period, parameters):
        date = benunit.project(hb_childcare_assessment_date(benunit, period))
        eligible, _ = hb_childcare_children(benunit, period, parameters, date)
        return benunit.sum(eligible)
