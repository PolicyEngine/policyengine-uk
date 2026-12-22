from policyengine_uk.model_api import *


class firm_statutory_family_pay(Variable):
    value_type = float
    entity = Firm
    label = "Firm statutory family pay paid"
    documentation = (
        "Statutory maternity, adoption, paternity, shared parental, parental "
        "bereavement and neonatal care pay the firm pays in the year: the "
        "payments an employer can recover from HMRC. Statutory sick pay is "
        "not included."
    )
    definition_period = YEAR
    unit = GBP
    adds = [
        "firm_smp_paid",
        "firm_sap_paid",
        "firm_spp_paid",
        "firm_shpp_paid",
        "firm_spbp_paid",
        "firm_sncp_paid",
    ]
