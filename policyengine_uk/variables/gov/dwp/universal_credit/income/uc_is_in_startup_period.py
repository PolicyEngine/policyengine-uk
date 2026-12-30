from policyengine_uk.model_api import *


class uc_is_in_startup_period(Variable):
    value_type = bool
    entity = Person
    label = "In a start-up period for the Universal Credit"
    documentation = (
        "Whether this person is in a start-up period: the 12 months in which "
        "the minimum income floor doesn't apply. True covers the whole model "
        "year and no later one: enter it again if the 12 months run into the "
        "next year. Only 2020-21 and 2021-22 take over an earlier entry, "
        "because a start-up period running on 13 March 2020 kept its remaining "
        "months for after the floor returned in August 2021 (SI 2021/807 reg "
        "2(2)(b)). Enter false for a year in which it had ended."
    )
    reference = "https://www.legislation.gov.uk/uksi/2013/376/regulation/63"
    definition_period = YEAR
    default_value = False
