from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class scottish_landfill_tax(Variable):
    value_type = float
    entity = Firm
    label = "Scottish landfill tax"
    documentation = (
        "Scottish landfill tax on the firm's taxable disposals, for which "
        "the landfill site operator is liable (Landfill Tax (Scotland) Act "
        "2014 s.16(1)): the standard rate per tonne, and the lower rate per "
        "tonne of qualifying material (s.13). It is charged from 1 April "
        "2015 on a firm whose firm_region is Scotland, where UK landfill tax "
        "(landfill_tax) stopped on that day. Rates are read at 30 April, so "
        "the rates from 1 April apply to the whole year. The 2027-28 rates "
        "are announced, not yet law. This formula does not read "
        "gov.hmrc.landfill_tax.charged_in.scotland: a reform that switches "
        "that flag back on must also set these rates to 0, or both taxes "
        "are charged. firm_region is where the firm is based, while the tax "
        "follows the site, so a firm with sites in several nations needs one "
        "firm record per nation. Not modelled: the exemptions (ss.7-10; "
        "supply tonnes after them), credits, including the communities fund "
        "credit that ended for new contributions from 1 April 2026, "
        "disposals at unauthorised sites (s.16(3)), and any difference "
        "between the nations' lists of qualifying material (not compared). "
        "Scotland's ban on landfilling biodegradable municipal waste changes "
        "the tonnes supplied, not this rule."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/asp/2014/2/section/3",
        "https://www.legislation.gov.uk/asp/2014/2/section/13",
        "https://www.legislation.gov.uk/asp/2014/2/section/16",
    )

    def formula(firm, period, parameters):
        rate = parameters(period).gov.revenue_scotland.landfill_tax.rate
        region = firm("firm_region", period)
        standard = max_(firm("firm_landfill_tonnes_standard_rate", period), 0)
        lower = max_(firm("firm_landfill_tonnes_lower_rate", period), 0)
        tax = standard * rate.standard + lower * rate.lower
        return where(region == region.possible_values.SCOTLAND, tax, 0)
