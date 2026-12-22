from policyengine_uk.model_api import *


class firm_cir_fixed_ratio_debt_cap(Variable):
    value_type = float
    entity = Firm
    label = "Firm fixed ratio debt cap"
    documentation = (
        "The worldwide group's fixed ratio debt cap for the year: its adjusted "
        "net group-interest expense plus any excess debt cap generated in the "
        "previous period of account, under section 400(1) of TIOPA 2010. Amount "
        "supplied, including the excess debt cap carried forward under section "
        "400(3) to (7). Defaults to 0, which is the cap of a group with no net "
        "group-interest expense: with interest supplied but this left at 0, the "
        "basic interest allowance is 0 and only the £2 million de minimis "
        "amount applies, so supply it with the other interest figures."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/8/section/400",
        "https://www.legislation.gov.uk/ukpga/2010/8/section/413",
    )
