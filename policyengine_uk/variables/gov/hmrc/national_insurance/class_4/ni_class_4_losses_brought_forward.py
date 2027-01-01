from policyengine_uk.model_api import *
from policyengine_uk.utils.class_4_losses import class_4_losses_brought_forward


class ni_class_4_losses_brought_forward(Variable):
    value_type = float
    entity = Person
    label = "Trading losses brought forward for Class 4"
    documentation = (
        "Trading losses from earlier years not yet deducted from Class 4 "
        "profits, equal to the previous year's "
        "ni_class_4_losses_carried_forward. By default, losses are carried "
        "forward from the first year a trading_loss is supplied for, however "
        "many years back. Set this for a year to supply the unrelieved "
        "losses from before it; later years then build on that balance. "
        "For someone with a carried interest receipt, an entered 0 doesn't "
        "cancel an earlier trading_loss: leave that loss out instead. In a "
        "part-used balance, the part set against general income counts as "
        "left until last. "
        "Each loss counts once, in the year it is supplied for "
        "(ni_class_4_trading_loss), so a one-off loss needs no zeros in "
        "later years."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Social Security Contributions and Benefits Act 1992, Sch. 2 para. 3(1)(c) and (4)(b)",
            href="https://www.legislation.gov.uk/ukpga/1992/4/schedule/2/paragraph/3",
        ),
        dict(
            title="Income Tax Act 2007, ss. 83 and 84",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/84",
        ),
    ]

    def formula(person, period, parameters):
        return class_4_losses_brought_forward(person, period)
