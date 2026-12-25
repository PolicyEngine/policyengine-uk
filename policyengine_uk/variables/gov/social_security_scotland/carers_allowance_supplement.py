from policyengine_uk.model_api import *
from policyengine_uk.variables.household.demographic.country import Country


class carers_allowance_supplement(Variable):
    value_type = float
    entity = Person
    label = "Carer's Allowance Supplement"
    definition_period = YEAR
    unit = GBP
    documentation = (
        "Positive annual payment after overlap stands in for receipt on each "
        "qualifying date. Carer Support Payment first qualifies in the second "
        "half of 2023-24. From 15 March 2026 the weekly Scottish Carer "
        "Supplement replaces this payment for ordinary Carer Support Payment "
        "awards. From 2026-27 either benefit qualifies only if no weekly "
        "supplement is paid. Annual inputs cannot distinguish weeks of "
        "receipt. Overseas residence is outside the model."
    )
    reference = (
        "https://www.mygov.scot/carers-allowance-supplement",
        "https://www.legislation.gov.uk/asp/2018/9/section/81",
        "https://www.legislation.gov.uk/ssi/2023/302/schedule/1/paragraph/9",
        "https://www.legislation.gov.uk/ssi/2025/340/schedule/1/paragraph/2",
        "https://www.legislation.gov.uk/ssi/2025/340/regulation/6",
    )

    def formula_2018(person, period, parameters):
        year = period.start.year
        scotland = person.household("country", period) == Country.SCOTLAND
        first = second = person("carers_allowance", period) > 0
        if year >= 2023:
            paid = person("carer_support_payment", period) > 0
            second = second | paid
            if year >= 2024:
                first = first | paid
            if year >= 2026:
                weekly = person("scottish_carer_supplement", period) > 0
                first = second = first & ~weekly

        def amount(month):
            return parameters(
                f"{year}-{month:02d}-01"
            ).gov.social_security_scotland.carers_allowance_supplement.amount

        return scotland * (first * amount(4) + second * amount(10))
