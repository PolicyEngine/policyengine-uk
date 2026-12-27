from policyengine_uk.model_api import *


class firm_eii_certificate_holder(Variable):
    value_type = bool
    entity = Firm
    label = "Firm holds an EII Exemption Scheme certificate"
    documentation = (
        "Whether the firm's sites are covered by a valid certificate under "
        "the energy-intensive industries (EII) Exemption Scheme, the British "
        "Industry Supercharger certificate. It gates Network Charging "
        "Compensation (firm_network_charging_compensation_receipt). The "
        "same certificate underlies the levy exemptions in the electricity "
        "bill rules, which are different charges, so there is no double "
        "count. Defaults to false."
    )
    definition_period = YEAR
    hidden_input = True
    reference = "https://www.legislation.gov.uk/uksi/2024/409/regulation/13"
