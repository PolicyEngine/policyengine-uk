from policyengine_uk.model_api import *


class tax_free_childcare_self_employment_start_up_period(Variable):
    value_type = bool
    entity = Person
    label = "in a self-employment start-up period for Tax-Free Childcare"
    documentation = (
        "Whether this self-employed person is excused the minimum income test. "
        "Tax-Free Childcare excuses them in the 12 months after they start a "
        "trade, and for the three declarations that follow (SI 2015/448 reg "
        "11). England's working parent hours excuse them for 12 months from a "
        "declaration made in the trade's first 12 months (SI 2022/1134 reg "
        "17(3)(b); SI 2016/1257 reg 7 before December 2022). "
        "It applies only to the year it is entered for. Enter it again for "
        "each later year that time runs into."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/uksi/2015/448/regulation/11",
        "https://www.legislation.gov.uk/uksi/2022/1134/regulation/17",
    )
