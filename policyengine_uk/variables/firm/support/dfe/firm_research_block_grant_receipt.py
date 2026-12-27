from policyengine_uk.model_api import *


class firm_research_block_grant_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Research block grants received"
    documentation = (
        "An amount supplied, not a computed rule: formula research block "
        "grants the firm received in the year as a higher education "
        "provider, such as Research England quality-related research "
        "funding and its counterparts from the Scottish Funding Council and "
        "Medr. Each grant is worked out with the provider's own research "
        "results, so the provider supplies the amount. Research funding is "
        "a grant, not a sale: Exchequer support, a term of "
        "firm_exchequer_support_received. It is not netted off any tax. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.ukri.org/publications/research-england-funding-budgets-for-2026-to-2027/research-england-funding-budgets-2026-to-2027/"
