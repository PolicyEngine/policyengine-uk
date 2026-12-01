from policyengine_uk.model_api import *


class uc_renter_relevant_payments(Variable):
    value_type = float
    entity = BenUnit
    label = "Relevant payments for a Universal Credit renter"
    documentation = (
        "The annual sum of benunit_rent and assessed eligible service charges "
        "where there is rent liability. The housing costs element uses this "
        "sum before any private cap, social adjustments or contributions."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/26",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/27",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/23",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/24",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/34",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/35",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/22",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/23",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/33",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/34",
    )

    def formula(benunit, period, parameters):
        rent = benunit("benunit_rent", period)
        charges = benunit("uc_eligible_renter_service_charges", period)
        liable = benunit("benunit_is_rent_liable", period)
        return rent + where(liable, charges, 0)
