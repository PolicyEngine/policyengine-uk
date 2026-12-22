from policyengine_uk.model_api import *


class firm_ni_non_domestic_rhi_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Northern Ireland non-domestic RHI payments received by the firm"
    documentation = (
        "An amount supplied, not a computed rule: Renewable Heat Incentive "
        "payments the firm received in the year under the Northern Ireland "
        "non-domestic scheme, including the annual payments after the "
        "scheme's closure on 8 September 2026. The Department for the "
        "Economy (Northern Ireland) pays them from public funds, so this is "
        "Exchequer support. After closure each payment is an indexed tariff "
        "times deemed heat (capacity x 2017-19 load factor x 8,760 hours, "
        "tiered at a 15% load factor, capped for medium biomass and scaled "
        "by usage band) for each installation; a firm with several "
        "installations needs that set of inputs for each, more than the six "
        "the model allows for a computed rule, and the tier and usage-band "
        "terms date from 1 September 2026, so the amount is supplied. "
        "Defaults to 0. It is not netted off any tax."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.economy-ni.gov.uk/articles/renewable-heat-incentive-rhi-scheme-closure"
