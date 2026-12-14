from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_egl_receipts_before_allowance(Variable):
    value_type = float
    entity = Firm
    label = "Firm electricity generator levy receipts before the allowance"
    documentation = (
        "The generating undertaking's exceptional generation receipts for "
        "the whole year before the £10 million revenue allowance: its "
        "generation receipts less the benchmark amount for its generation "
        "and its allowable costs, the result of Step 4 of Finance (No. 2) "
        "Act 2023 s.279(5). Do not subtract the allowance: the levy does. "
        "The day-weighted rate in electricity_generator_levy does the time "
        "apportionment, so for 2022-23 supply the whole year's figure, not "
        "only that from 1 January 2023. Only undertakings generating more "
        "than 50,000 MWh in the period are liable; supply 0 for the rest. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2023/30/section/279"
