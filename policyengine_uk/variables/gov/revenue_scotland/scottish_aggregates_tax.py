from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class scottish_aggregates_tax(Variable):
    value_type = float
    entity = Firm
    label = "Scottish aggregates tax"
    documentation = (
        "Scottish aggregates tax on taxable aggregate the firm is responsible "
        "for subjecting to commercial exploitation in Scotland, for which it is "
        "liable (Aggregates Tax and Devolved Taxes Administration (Scotland) "
        "Act 2024 s.8): the rate per tonne (s.12). It is charged from 1 April "
        "2026 on a firm whose firm_region is Scotland, where the UK aggregates "
        "levy (aggregates_levy) stopped on that day. Rates are read at 30 "
        "April, so the rate from 1 April applies to the whole year. The 2027-28 "
        "rate is announced, not yet law. This formula does not read "
        "gov.hmrc.aggregates_levy.charged_in.scotland: a reform that switches "
        "that flag back on must also set this rate to 0, or both are charged. "
        "Not modelled: exempt aggregate (s.6) and tax credits (s.15), so supply "
        "tonnes after them; and aggregate that crosses the border. firm_region "
        "is where the firm is based, while the tax follows where the aggregate "
        "is exploited: a supplier in the rest of the UK who delivers to "
        "Scotland owes this tax, unless UK levy was already charged on the "
        "aggregate and not credited in full (s.7(9A)), and a Scottish site that "
        "delivers straight to the rest of the UK owes the UK levy. A firm "
        "active in several nations needs one firm record per nation. While the "
        "two rates are equal, only the split between the taxes is affected."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/asp/2024/14/section/1",
        "https://www.legislation.gov.uk/asp/2024/14/section/7",
        "https://www.legislation.gov.uk/asp/2024/14/section/8",
        "https://www.legislation.gov.uk/asp/2024/14/section/12",
        "https://revenue.scot/taxes/scottish-aggregates-tax-sat/sat-guidance/cross-border-transactions",
    )

    def formula(firm, period, parameters):
        rate = parameters(period).gov.revenue_scotland.aggregates_tax.rate
        region = firm("firm_region", period)
        tonnes = max_(firm("firm_aggregates_levy_tonnes", period), 0)
        return where(region == region.possible_values.SCOTLAND, tonnes * rate, 0)
