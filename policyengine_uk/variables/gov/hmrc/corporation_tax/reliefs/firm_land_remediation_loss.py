from policyengine_uk.model_api import *


class firm_land_remediation_loss(Variable):
    value_type = float
    entity = Firm
    label = "Firm qualifying land remediation loss"
    documentation = (
        "Loss on which a company claims the land remediation tax credit (CTA "
        "2009 s.1152): the lower of the unrelieved loss and 150% of the "
        "qualifying land remediation expenditure. The loss is the negative "
        "part of firm_profits_before_losses, so it is already after relief "
        "against the same period's other profits, which s.1153(1)(a) counts "
        "whether or not claimed. The model takes that figure to include the "
        "additional deduction (firm_land_remediation_additional_deduction) "
        "and takes the trade and the UK property business together. It is "
        "then reduced, as s.1153(1)(b) and (c) require, by the loss carried "
        "back (firm_trading_loss_carried_back and, on cessation, "
        "firm_terminal_loss_carried_back) and the loss surrendered as "
        "group relief (firm_trading_loss_surrendered), and, as a modelling "
        "choice so that one loss is not surrendered twice, by the loss "
        "surrendered for an SME R&D payable credit "
        "(firm_rd_surrenderable_loss). Losses brought forward are ignored "
        "(s.1153(2)). The model takes the whole loss as surrendered for the "
        "credit; the loss carried forward falls by the same amount "
        "(s.1158), which the input firm_losses_brought_forward of the next "
        "year must reflect."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1152",
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1153",
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1158",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.corporation_tax.reliefs.land_remediation
        loss = max_(-firm("firm_profits_before_losses", period), 0)
        relieved = (
            firm("firm_trading_loss_carried_back", period)
            + firm("firm_terminal_loss_carried_back", period)
            + max_(firm("firm_trading_loss_surrendered", period), 0)
            + firm("firm_rd_surrenderable_loss", period)
        )
        unrelieved = max_(loss - relieved, 0)
        spend = max_(firm("firm_land_remediation_expenditure", period), 0)
        return min_(unrelieved, p.loss_cap_rate * spend)
