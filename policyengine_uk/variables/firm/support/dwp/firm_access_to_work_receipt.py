from policyengine_uk.model_api import *


class firm_access_to_work_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Access to Work refunds received"
    documentation = (
        "An amount supplied, not a computed rule: Access to Work grant the "
        "firm was refunded in the year for approved support for disabled "
        "workers. Each award is assessed case by case, so the firm supplies "
        "the amount. Exchequer support: a term of "
        "firm_exchequer_support_received. It is not netted off any tax. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/government/publications/access-to-work-guide-for-employers/access-to-work-factsheet-for-employers"
