from policyengine_uk.model_api import *


class firm_england_council_tax_premium_paid(Variable):
    value_type = float
    entity = Firm
    label = "Council tax premium on empty and second homes (England)"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the council "
        "tax premium the firm paid as owner of long-term empty dwellings or "
        "second homes in England, above the council tax it would otherwise "
        "pay: up to 100% on homes empty a year or more (200% after 5 years, "
        "300% after 10) and up to 100% on second homes, as each council "
        "sets (Local Government Finance Act 1992 ss11B to 11D). A term of "
        "firm_statutory_levies through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/government/publications/long-term-empty-homes-and-second-homes-council-tax-premiums-and-exceptions/guidance-on-the-implementation-of-the-council-tax-premiums-on-long-term-empty-homes-and-second-homes"
