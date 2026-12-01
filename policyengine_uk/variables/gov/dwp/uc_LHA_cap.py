from policyengine_uk.model_api import *
from policyengine_uk.utils.lha import benunit_lha


class uc_LHA_cap(Variable):
    value_type = float
    entity = BenUnit
    label = "Universal Credit private rent capped at the LHA"
    documentation = (
        "The lower of the benefit unit's annual rent and 12 times the "
        "monthly Local Housing Allowance for its Broad Rental Market Area "
        "and Universal Credit category, before housing cost contributions. "
        "The monthly determination has its own national maxima. "
        "For determinations before April 2020, the model reads the published "
        "monthly rate where available and converts the weekly rate otherwise. "
        "From April 2020 the model estimates missing monthly percentile "
        "rents from weekly percentile rents before applying monthly rate "
        "limits. The Northern Ireland March 2020 monthly floor also uses "
        "a weekly conversion where the monthly figure is missing."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/22",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/25",
        "https://www.legislation.gov.uk/uksi/2013/382/schedule/1",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/21",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/24",
        "https://www.legislation.gov.uk/nisr/2016/222/schedule/1",
        "https://www.gov.uk/government/collections/universal-credit-local-housing-allowance-rates",
    ]

    def formula(benunit, period, parameters):
        rent = benunit("benunit_rent", period)
        monthly = benunit_lha(benunit, period, "rate", universal_credit=True)
        return min_(rent, monthly * MONTHS_IN_YEAR)
