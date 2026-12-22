from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class aggregates_levy(Variable):
    value_type = float
    entity = Firm
    label = "Aggregates levy"
    documentation = (
        "Aggregates levy on taxable aggregate the firm subjects to "
        "commercial exploitation, for which it is liable (Finance Act 2001 "
        "s.16(3)): the rate per tonne (s.16(4)). From 1 April 2026 it is "
        "charged in England, Wales and Northern Ireland only (s.16(2)), so "
        "from firm_region a firm in Scotland pays none; Scotland's own "
        "aggregates tax (scottish_aggregates_tax) replaces it there. Rates are "
        "read at 30 April, so the rate from 1 April applies to the whole "
        "year. Not modelled: the exemptions and reliefs (supply tonnes "
        "after them), the tax credits, and the Northern Ireland aggregates "
        "levy credit scheme."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2001/9/section/16",
        "https://www.legislation.gov.uk/uksi/2026/355/regulation/2/made",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.aggregates_levy
        region = firm("firm_region", period)
        excluded = (region == region.possible_values.SCOTLAND) & (
            not p.charged_in.scotland
        )
        tonnes = max_(firm("firm_aggregates_levy_tonnes", period), 0)
        return where(excluded, 0, tonnes * p.rate)
