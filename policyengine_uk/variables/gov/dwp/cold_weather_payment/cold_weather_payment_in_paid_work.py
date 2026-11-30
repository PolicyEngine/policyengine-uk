from policyengine_uk.model_api import *


class cold_weather_payment_in_paid_work(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "In employment or gainful self-employment for Cold Weather Payment"
    documentation = (
        "Whether the person works under a contract of service or holds an "
        "office, including elective office, or is gainfully self-employed. "
        "The annual proxy reads employee status, employment income or the "
        "Universal Credit gainful self-employment indicator. Set this input "
        "if those proxies misstate the claimant's position on any day of a "
        "recorded spell or on the day the Met Office supplies the forecast."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/1988/1724/regulation/1A",
        "https://www.legislation.gov.uk/nisr/2017/116/regulation/3/made",
    )

    def formula(person, period, parameters):
        status = person("employment_status", period)
        return (
            (status == status.possible_values.FT_EMPLOYED)
            | (status == status.possible_values.PT_EMPLOYED)
            | (person("employment_income", period) > 0)
            | person("uc_is_in_gainful_self_employment", period)
        )
