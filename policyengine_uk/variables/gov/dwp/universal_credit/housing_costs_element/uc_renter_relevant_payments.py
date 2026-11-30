from policyengine_uk.model_api import *


class uc_renter_relevant_payments(Variable):
    value_type = float
    entity = BenUnit
    label = "Relevant payments for a Universal Credit renter"
    documentation = (
        "The annual total of rent and eligible service charges attributable "
        "to the claim before the Local Housing Allowance cap and housing "
        "cost contributions."
    )
    definition_period = YEAR
    unit = GBP
    adds = ["benunit_rent", "uc_eligible_renter_service_charges"]
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/23",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/24",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/34",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/35",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/22",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/23",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/33",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/34",
    )
