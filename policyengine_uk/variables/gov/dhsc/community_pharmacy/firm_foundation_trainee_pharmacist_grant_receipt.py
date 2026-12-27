from policyengine_uk.model_api import *


class firm_foundation_trainee_pharmacist_grant_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Foundation trainee pharmacist grant received (England)"
    documentation = (
        "The training grant NHS England paid the firm in the year for "
        "foundation trainee pharmacist places in its community pharmacies in "
        "England. Formula: firm_foundation_trainee_pharmacist_places times "
        "the annual grant per place (£28,196 from 1 September 2026). The "
        "uplift of payments made between 1 April and 31 August 2026 and the "
        "earlier rate are not modelled. Exchequer support: a term of "
        "firm_exchequer_support_received, so supplied NHS income such as "
        "firm_pharmacy_other_nhs_income must leave it out. It is not netted "
        "off any tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://faq.nhsbsa.nhs.uk/knowledgebase/article/KA-03206/en-us"

    def formula(firm, period, parameters):
        rate = parameters(
            period
        ).gov.dhsc.community_pharmacy.foundation_trainee_pharmacist_grant
        places = max_(firm("firm_foundation_trainee_pharmacist_places", period), 0)
        return places * rate
