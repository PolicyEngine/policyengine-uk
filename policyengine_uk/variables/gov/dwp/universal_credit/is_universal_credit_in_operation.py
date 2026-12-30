from policyengine_uk.model_api import *


class is_universal_credit_in_operation(Variable):
    value_type = bool
    entity = BenUnit
    label = "Universal Credit is in operation where the family lives"
    documentation = (
        "Whether the law lets a family claim Universal Credit where it lives. "
        "In Northern Ireland the first claims were possible on 27 September "
        "2017 in listed postcode districts, and in every district from 5 "
        "December 2018 "
        "(gov.dwp.universal_credit.in_operation_in_northern_ireland). The "
        "annual model opens claims there from 2018-19. It is true everywhere "
        "else, including for an unknown country: Great Britain's roll-out by "
        "postcode is not modelled."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/nisr/2017/190/article/4/made",
        "https://www.legislation.gov.uk/nisr/2018/138/article/3/made",
    )

    def formula(benunit, period, parameters):
        p = parameters(period).gov.dwp.universal_credit
        country = benunit.household("country", period)
        in_northern_ireland = country == country.possible_values.NORTHERN_IRELAND
        return where(in_northern_ireland, p.in_operation_in_northern_ireland, True)
