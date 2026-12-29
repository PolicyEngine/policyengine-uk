from policyengine_uk.model_api import *


class is_employed_or_holds_office(Variable):
    value_type = bool
    entity = Person
    label = "Employed under a contract of service or holding an office"
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/1988/1724/regulation/1A"
    documentation = (
        "For Cold Weather Payment, annual employment status, wages, statutory "
        "pay or a full-year directorship indicate a continuing contract or "
        "office. Set this directly if the position during the cold period "
        "differs. Gainful self-employment is tested separately."
    )

    def formula(person, period, parameters):
        status = person("employment_status", period)
        employment = status.possible_values
        return (
            (status == employment.FT_EMPLOYED)
            | (status == employment.PT_EMPLOYED)
            | (person("employment_income", period) > 0)
            | (person("statutory_sick_pay", period) > 0)
            | (person("statutory_maternity_pay_received", period) > 0)
            | (person("statutory_paternity_pay_received", period) > 0)
            | person("is_full_year_category_a_director", period)
        )
