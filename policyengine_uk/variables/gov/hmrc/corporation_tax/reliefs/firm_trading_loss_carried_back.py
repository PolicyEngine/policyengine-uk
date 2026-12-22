from policyengine_uk.model_api import *


class firm_trading_loss_carried_back(Variable):
    value_type = float
    entity = Firm
    label = "Firm trading loss carried back"
    documentation = (
        "Trading loss of the year set against the profits of the previous "
        "12 months (CTA 2010 s.37(3)(b)): the lower of the loss left after "
        "relief against the same year's other profits and the earlier "
        "year's profits still available (firm_carry_back_profits_available). "
        "The loss is the negative part of firm_profits_before_losses, less "
        "the loss surrendered as group relief (firm_trading_loss_surrendered) "
        "and the loss surrendered for an SME R&D payable credit "
        "(firm_rd_surrenderable_loss), which the model takes to come first. "
        "The model assumes every company that can carry a loss back does "
        "so, ahead of any land remediation tax credit. A negative "
        "firm_non_trading_profits counts as part of the loss. Not modelled: "
        "the extended 3-year carry-back for periods ending 1 April 2020 to "
        "31 March 2022 (Finance Act 2021), and terminal loss relief "
        "over 3 years on cessation (s.39)."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/37",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/39",
    )

    def formula(firm, period, parameters):
        loss = max_(-firm("firm_profits_before_losses", period), 0)
        surrendered = max_(firm("firm_trading_loss_surrendered", period), 0) + firm(
            "firm_rd_surrenderable_loss", period
        )
        available = max_(loss - surrendered, 0)
        earlier_profits = max_(firm("firm_carry_back_profits_available", period), 0)
        return min_(available, earlier_profits)
