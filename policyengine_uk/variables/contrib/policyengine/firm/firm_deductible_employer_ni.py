from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_deductible_employer_ni(Variable):
    value_type = float
    entity = Firm
    label = "Firm employer National Insurance on pay, before the Employment Allowance"
    documentation = (
        "Secondary Class 1 contributions before the Employment Allowance, "
        "Class 1A contributions and off-payroll employer contributions: "
        "deductible in working out trading profits (BIM42523), and carried "
        "on the household side, which puts a change in them on pay, prices "
        "and capital by the employer National Insurance incidence "
        "parameters. A memo used by the corporation tax feedback "
        "(firm_deductible_cost_change)."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.gov.uk/hmrc-internal-manuals/business-income-manual/bim42523"
    )
    adds = [
        "firm_employer_ni_before_allowance",
        "firm_class_1a_ni",
        "firm_off_payroll_employer_ni",
    ]
