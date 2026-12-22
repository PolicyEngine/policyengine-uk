from policyengine_uk.model_api import *


class firm_redundancy_time_off_employees(Variable):
    value_type = float
    entity = Firm
    label = "Redundant employees who take paid time off to look for work"
    documentation = (
        "Employees under notice of redundancy, with at least 2 years' continuous "
        "employment, who take paid time off to look for work or arrange training (ERA "
        "1996 ss.52 and 53). firm_redundancy_time_off_pay pays each the most the law "
        "allows, 40% of a week's pay, using firm_redundancy_weekly_pay. Defaults to "
        "0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "person"
    reference = (
        "https://www.legislation.gov.uk/ukpga/1996/18/section/52",
        "https://www.legislation.gov.uk/ukpga/1996/18/section/53",
    )
