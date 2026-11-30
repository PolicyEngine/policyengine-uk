from policyengine_uk.model_api import *
from policyengine_uk.utils.lha import benunit_lha


class BRMA_LHA_rate(Variable):
    value_type = float
    entity = BenUnit
    label = "Annual LHA rate from the weekly table for the Universal Credit category"
    documentation = (
        "The weekly Local Housing Allowance determined for the benefit unit's "
        "Broad Rental Market Area, read for its Universal Credit category "
        "(LHA_category) and annualised over 52 weeks. Housing Benefit reads "
        "the same weekly determination for its own category: see "
        "housing_benefit_LHA_rate. Universal Credit uses the monthly "
        "determination: see uc_LHA_cap."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        "https://www.legislation.gov.uk/uksi/1997/1984/schedule/3B",
        "https://www.legislation.gov.uk/uksi/1997/1995/schedule/3B",
        "https://www.legislation.gov.uk/nisr/2008/100/schedule",
        "https://www.gov.uk/government/collections/local-housing-allowance-lha-rates",
    ]

    def formula(benunit, period, parameters):
        return benunit_lha(benunit, period, "rate") * WEEKS_IN_YEAR
