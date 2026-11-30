from policyengine_uk.model_api import *


class uc_eligible_renter_service_charges(Variable):
    value_type = float
    entity = BenUnit
    label = "Eligible renter service charges for Universal Credit"
    documentation = (
        "Annual eligible service charges attributable to this Universal Credit "
        "renter's claim. Supply the assessed amount after any joint tenant "
        "allocation. Include each charge once across this input and "
        "benunit_rent."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/1/paragraph/7",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/1/paragraph/8",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/1/paragraph/8",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/1/paragraph/9",
    )
