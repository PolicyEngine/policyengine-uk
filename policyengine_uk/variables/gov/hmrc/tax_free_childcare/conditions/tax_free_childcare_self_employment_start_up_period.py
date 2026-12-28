from policyengine_uk.model_api import *


class tax_free_childcare_self_employment_start_up_period(Variable):
    value_type = bool
    entity = Person
    label = "in a self-employment start-up period for Tax-Free Childcare"
    documentation = (
        "Whether this self-employed person is excused the minimum income. "
        "Tax-Free Childcare excuses the first declaration made in the trade's "
        "first 12 months, and those of the three entitlement periods after the "
        "12 months (SI 2015/448 reg 11). England's working parent hours excuse "
        "12 months from a declaration made in that first year (SI 2022/1134 reg "
        "17(3)(b); SI 2016/1257 reg 7 before December 2022). True covers the "
        "whole model year and no later one, in both schemes: enter it again for "
        "each year in which the exemption lasts."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/uksi/2015/448/regulation/11",
        "https://www.legislation.gov.uk/uksi/2022/1134/regulation/17",
    )
