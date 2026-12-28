from policyengine_uk.model_api import *


class war_widows_supplementary_pension(Variable):
    value_type = float
    entity = Person
    label = "Exempt supplementary war widow’s or widower’s pension (if omitted, Income Support counts the whole pension before the weekly disregard)"
    documentation = (
        "The part of war_widows_pension exempt under Schedule 9 paragraph 54, "
        "including the supplementary pension under article 23(2) of the "
        "Service Pensions Order 2006. Include it in the gross pension. If omitted, Income Support assumes no supplementary pension."
    )
    definition_period = YEAR
    unit = GBP
    default_value = 0
    reference = (
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/9/paragraph/54",
        "https://www.legislation.gov.uk/uksi/2006/606/article/23",
    )
