from policyengine_uk.model_api import *


class is_in_esa_assessment_phase(Variable):
    value_type = bool
    entity = Person
    label = "In the assessment phase of Employment and Support Allowance"
    documentation = (
        "Whether this person is still in the assessment phase of their "
        "Employment and Support Allowance: DWP has not yet decided their "
        "capability for work, so the award has no support component and they "
        "are not in the work-related activity group. The phase usually lasts "
        "13 weeks, or longer if the decision takes longer. Housing Benefit "
        "makes no deduction for a non-dependant under 25 on income-related "
        "ESA in this phase. Only that rule reads this input, and it needs an "
        "income-related award as well (is_on_income_related_esa). Someone "
        "with an award is otherwise assumed to have the support component: "
        "set esa_includes_support_component to false for them too. The value "
        "holds for the whole year it is supplied for and no other: supply it "
        "for each year in which it is true. It is false unless supplied."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/ukpga/2007/5/section/24",
        "https://www.legislation.gov.uk/ukpga/2007/5/section/4",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/74",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/55",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/72",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/53",
    )
