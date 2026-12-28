from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ring_fence_profits(Variable):
    value_type = float
    entity = Firm
    label = "Firm ring fence profits"
    documentation = (
        "The company's profits from oil and gas extraction in the UK or on the "
        "UK continental shelf (its ring fence trade and gains, sections 276 to "
        "279 of the Corporation Tax Act 2010) chargeable to corporation tax. "
        "Keep them out of firm_taxable_trading_profit and "
        "firm_non_trading_profits, and their capital spending and losses out of "
        "the other firm inputs. Supply them after capital allowances, ring "
        "fence losses, ring fence expenditure supplement and group relief, or "
        "before losses brought forward and earlier supplement where those are "
        "supplied in firm_ring_fence_losses_brought_forward: one or the "
        "other, never both. Either way they are "
        "before the decommissioning special allowance and the first-year "
        "allowance on ring fence plant, which the model takes off "
        "(firm_ring_fence_reliefs), and before any R&D expenditure credit or SME additional deduction, which "
        "the model adds where firm_rd_in_ring_fence_trade is true. Negative for "
        "a loss in the year. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/276",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/279",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/304",
    )
