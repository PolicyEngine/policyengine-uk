from policyengine_uk.model_api import *


class firm_research_and_development_allowance(Variable):
    value_type = float
    entity = Firm
    label = "Firm research and development allowance"
    documentation = (
        "Research and development allowance under Part 6 of the Capital "
        "Allowances Act 2001: the whole of the qualifying expenditure, net of "
        "any disposal value in the same period, in the year it is incurred "
        "(s.441). Spend before the trade starts, the balancing charge when a "
        "disposal value exceeds the unallowed expenditure, and a "
        "claim for less than the full allowance are not modelled."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2001/2/section/441"

    def formula(firm, period, parameters):
        rate = parameters(
            period
        ).gov.hmrc.corporation_tax.capital_allowances.other.research_and_development_allowance_rate
        spend = max_(
            firm("firm_research_and_development_capital_expenditure", period), 0
        )
        return rate * spend
