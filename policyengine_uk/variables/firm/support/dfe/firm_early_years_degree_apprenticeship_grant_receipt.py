from policyengine_uk.model_api import *


class firm_early_years_degree_apprenticeship_grant_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Early years teacher degree apprenticeship employer grant received"
    documentation = (
        "An amount supplied, not a computed rule: The employer support "
        "grant the firm received in the year for staff on the early years "
        "teacher degree apprenticeship (England; £8,000 per apprentice, "
        "paid through the training provider). The announcement does not say "
        "when it starts or whether it is paid once or each year, so the "
        "firm supplies the amount. Exchequer support: a term of "
        "firm_exchequer_support_received. It is not netted off any tax. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/government/news/new-employer-grant-to-boost-quality-in-early-years-education"
