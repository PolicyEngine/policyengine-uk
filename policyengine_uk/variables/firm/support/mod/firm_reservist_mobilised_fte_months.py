from policyengine_uk.model_api import *


class firm_reservist_mobilised_fte_months(Variable):
    value_type = float
    entity = Firm
    label = "Months reservist employees were mobilised (full-time equivalent)"
    documentation = (
        "The calendar months in the year for which the firm's reservist "
        "employees were mobilised, each month counted as contracted hours "
        "divided by 35 for a contract under 35 hours a week, and a part "
        "month counted by its days. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    reference = "https://www.legislation.gov.uk/uksi/2014/2410/regulation/3"
