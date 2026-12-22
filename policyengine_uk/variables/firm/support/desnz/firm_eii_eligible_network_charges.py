from policyengine_uk.model_api import *


class firm_eii_eligible_network_charges(Variable):
    value_type = float
    entity = Firm
    label = "Network charges eligible for Network Charging Compensation"
    documentation = (
        "Electricity network charges the firm incurred in the year on sites "
        "covered by its EII Exemption Scheme certificate: transmission "
        "(TNUoS), distribution (DUoS) and balancing (BSUoS) use-of-system "
        "charges, including annual connection charges and losses. Excludes "
        "the AAHEDC and new-connection costs. Read by "
        "firm_network_charging_compensation_receipt. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2024/409/regulation/13"
