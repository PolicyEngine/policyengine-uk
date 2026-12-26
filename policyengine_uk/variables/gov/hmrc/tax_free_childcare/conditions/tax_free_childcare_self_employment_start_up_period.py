from policyengine_uk.model_api import *


class tax_free_childcare_self_employment_start_up_period(Variable):
    value_type = bool
    entity = Person
    label = "in a self-employment start-up period for Tax-Free Childcare"
    documentation = (
        "Whether this self-employed person is excused the minimum income test. "
        "The earlier Tax-Free Childcare rule referred to a first declaration "
        "within the trade's first 12 months. From 1 December 2022 the exemption "
        "covers the first declaration if made in those months and declarations "
        "in the three entitlement periods immediately "
        "after the start-up period (SI 2015/448 reg 11). England's working "
        "parent hours previously covered a declaration in the start-up period "
        "and the next three declarations (SI 2016/1257 reg 7). From that date "
        "they cover 12 months from a declaration in the first year, provided "
        "no self-employment began in the preceding five years (SI 2022/1134 "
        "reg 17). Enter this flag again for each year it applies. It controls "
        "both schemes and cannot represent different exemption periods."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/uksi/2015/448/regulation/11",
        "https://www.legislation.gov.uk/uksi/2022/1134/regulation/17",
    )
