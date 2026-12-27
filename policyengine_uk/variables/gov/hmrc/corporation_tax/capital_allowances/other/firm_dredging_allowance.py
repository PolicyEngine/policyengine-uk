from policyengine_uk.model_api import *


class firm_dredging_allowance(Variable):
    value_type = float
    entity = Firm
    label = "Firm dredging writing-down allowance"
    documentation = (
        "Dredging writing-down allowance (Capital Allowances Act 2001 "
        "s.487): 4% a year of the qualifying expenditure, for the 25 years "
        "from the start of the period in which it was incurred. The last "
        "year's cap at the unallowed expenditure (s.487(5)), balancing "
        "allowances when the trade ends, proration for a short "
        "period and a claim for less are not modelled."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2001/2/section/487"

    def formula(firm, period, parameters):
        rate = parameters(
            period
        ).gov.hmrc.corporation_tax.capital_allowances.other.dredging_rate
        spend = max_(firm("firm_dredging_qualifying_expenditure", period), 0)
        return rate * spend
