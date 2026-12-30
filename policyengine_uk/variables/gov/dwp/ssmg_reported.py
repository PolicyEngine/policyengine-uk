from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import is_supplied_input


def saved_scottish_receipt(person, period):
    """Only an entry for 2018-19 itself can identify a saved claim."""
    reported = person("ssmg_reported", period)
    if is_supplied_input(person, "ssmg_reported", period, reported):
        return reported
    return np.zeros_like(reported)


class ssmg_reported(Variable):
    label = "Sure Start Maternity Grant (reported)"
    documentation = (
        "For Scotland in 2018-19 only that year's entry counts, so enter the "
        "Sure Start amount for a claim made before 10 December 2018 and leave "
        "it blank for a later claim or a Best Start Grant."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
