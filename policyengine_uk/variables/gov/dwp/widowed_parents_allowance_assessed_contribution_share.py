from policyengine_uk.model_api import *


class widowed_parents_allowance_assessed_contribution_share(Variable):
    value_type = float
    entity = Person
    label = "Share of the full Widowed Parent's Allowance rate earned by contributions"
    documentation = (
        "The partner's qualifying National Insurance years divided by the "
        "number needed for the full rate, rounded up to a whole per cent: "
        "0.73 for 73%. Under 0.25, no basic allowance is paid. Enter 1 for a "
        "husband, wife or civil partner who died because of an accident at "
        "work or a disease caused by work."
    )
    definition_period = YEAR
    unit = "/1"
    default_value = 1
    reference = (
        "https://www.legislation.gov.uk/uksi/1979/642/regulation/6",
        "https://www.legislation.gov.uk/ukpga/1992/4/schedule/3/paragraph/5",
        "https://www.legislation.gov.uk/ukpga/1992/4/section/60",
    )
