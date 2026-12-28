from policyengine_uk.model_api import *
from policyengine_uk.utils.firm_loss_reliefs import (
    terminal_loss_set_against_earlier_years,
)


class firm_terminal_loss_carried_back(Variable):
    value_type = float
    entity = Firm
    label = "Firm terminal loss carried back 2 and 3 years"
    documentation = (
        "For a company that has ceased its trade (firm_ceased_trade), the "
        "part of the year's trading loss set against the profits of the "
        "second and third years before (CTA 2010 s.39(2) reads the 12 months "
        "of s.37(3)(b) as 3 years). It starts from what is left after the "
        "same year's other profits, group relief, the loss surrendered for an "
        "SME R&D payable credit and the 12-month carry-back "
        "(firm_trading_loss_carried_back), and takes the later year first "
        "(s.37(4)). The model takes the year as the final 12 months of the "
        "trade, so the whole loss is a terminal loss; the time share of a "
        "straddling period (s.39(3)(b)) is not modelled, nor is terminal "
        "relief for losses brought forward that the last period cannot use "
        "(s.45F). Only the ordinary trade: a ring fence loss never enters, "
        "and its carry-back is the supplied "
        "firm_ring_fence_decommissioning_carry_back_repayment."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/39",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/37",
    )

    def formula(firm, period, parameters):
        two_years, three_years = terminal_loss_set_against_earlier_years(firm, period)
        return two_years + three_years
