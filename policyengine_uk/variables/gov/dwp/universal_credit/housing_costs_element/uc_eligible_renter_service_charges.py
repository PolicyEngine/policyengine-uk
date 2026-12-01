from policyengine_uk.model_api import *


class uc_eligible_renter_service_charges(Variable):
    value_type = float
    entity = BenUnit
    label = "Eligible renter service charges for Universal Credit"
    documentation = (
        "For a Schedule 4 renter, supply 12 times the assessed monthly eligible "
        "charge after statutory exclusions, penny rounding and any joint-tenant "
        "allocation. Enter each eligible charge once across this input and "
        "benunit_rent. Exclude ineligible charges from the rent amount used for UC."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/1/paragraph/7",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/1/paragraph/8",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/7",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/31",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/1/paragraph/8",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/1/paragraph/9",
    )
