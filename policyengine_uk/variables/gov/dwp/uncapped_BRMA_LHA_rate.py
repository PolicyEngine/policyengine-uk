from policyengine_uk.model_api import *
from policyengine_uk.utils.lha import benunit_lha


class uncapped_BRMA_LHA_rate(Variable):
    value_type = float
    entity = BenUnit
    label = "Annual LHA percentile rent before rate limits"
    documentation = (
        "The weekly percentile rent for the benefit unit's Broad Rental "
        "Market Area and Universal Credit category, multiplied by 52. The "
        "model starts from published 30th-percentile rents, projects rents "
        "using the private rent index when needed, and uses rent-list ratios "
        "for other percentiles. It uses restatements from the listed held "
        "tables where both cells are available, before the national "
        "maximum, anomalous-rate rule and March 2020 minimum. "
        "For determinations before April 2020, it uses "
        "the published weekly rate if the percentile rent is missing."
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
        return benunit_lha(benunit, period, "percentile") * WEEKS_IN_YEAR
