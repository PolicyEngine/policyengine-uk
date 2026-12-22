from policyengine_uk.model_api import *


class firm_mineral_extraction_allowance(Variable):
    value_type = float
    entity = Firm
    label = "Firm mineral extraction writing-down allowance"
    documentation = (
        "Mineral extraction writing-down allowance (Capital Allowances Act "
        "2001 s.418): 10% of unrelieved expenditure on acquiring mineral "
        "assets and 25% of other unrelieved qualifying expenditure, each "
        "after disposal receipts. Not modelled: balancing allowances and "
        "charges, the 100% first-year allowance for ring fence trades "
        "(ring fence profits are supplied after allowances), "
        "proration for a short period or part-year trade, and a claim for "
        "less than the full allowance."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2001/2/section/418"

    def formula(firm, period, parameters):
        p = parameters(
            period
        ).gov.hmrc.corporation_tax.capital_allowances.other.mineral_extraction
        assets = max_(firm("firm_mineral_asset_unrelieved_expenditure", period), 0)
        other = max_(firm("firm_mineral_extraction_unrelieved_expenditure", period), 0)
        return p.mineral_asset_rate * assets + p.other_rate * other
