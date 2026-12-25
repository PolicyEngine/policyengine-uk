from policyengine_uk.model_api import *


def class_4_loss_relief(person, period, brought_forward):
    """The losses deducted in a year that opens with ``brought_forward``.

    Carried interest is a trade of its own from 2026-27 (ITTOIA 2005 s. 23I),
    and a loss carried forward reduces only the profits of the trade that made
    it (ITA 2007 s. 83(3)).
    """
    profits = person("ni_class_4_profits_before_losses", period)
    other_trades = max_(profits - person("carried_interest_profits", period), 0)
    losses = person("ni_class_4_trading_loss", period) + min_(
        brought_forward, other_trades
    )
    return min_(losses, profits)


class ni_class_4_loss_relief(Variable):
    value_type = float
    entity = Person
    label = "Trading losses deducted from Class 4 profits"
    documentation = (
        "Trading losses set against the year's Class 4 profits under SSCBA "
        "1992 Sch. 2 para. 3: losses brought forward and the year's own "
        "loss (ni_class_4_trading_loss), up to the profits. Unlike income "
        "tax, a loss only ever reduces trade profits for Class 4: where it "
        "is set against other income for income tax, it still reduces the "
        "year's Class 4 profits, and any excess is carried forward (para. "
        "3(4)). Assumes the year's loss is claimed in that year: carry-back "
        "claims (ITA 2007 ss. 64(2)(b), 72 and 89) are not modelled. Losses "
        "are pooled across trades, though s. 83 carries a loss forward only "
        "against the same trade. The deemed trade of carried interest "
        "(carried_interest_profits) is kept apart: losses brought forward "
        "never reduce it."
    )
    definition_period = YEAR
    unit = GBP
    reference = dict(
        title="Social Security Contributions and Benefits Act 1992, Sch. 2 para. 3",
        href="https://www.legislation.gov.uk/ukpga/1992/4/schedule/2/paragraph/3",
    )

    def formula(person, period, parameters):
        return class_4_loss_relief(
            person,
            period,
            max_(person("ni_class_4_losses_brought_forward", period), 0),
        )
