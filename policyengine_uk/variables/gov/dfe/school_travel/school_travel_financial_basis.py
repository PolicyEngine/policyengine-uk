from policyengine_uk.model_api import *
from policyengine_uk.utils.school_travel import SchoolTravelFinancialBasis


class school_travel_financial_basis(Variable):
    value_type = Enum
    possible_values = SchoolTravelFinancialBasis
    default_value = SchoolTravelFinancialBasis.UNKNOWN
    entity = Person
    label = "School travel financial basis"
    definition_period = YEAR
    quantity_type = STOCK
    reference = "https://www.legislation.gov.uk/ukpga/1996/56/schedule/35B"
    documentation = "TARGETED_FSM_512ZB4, NEITHER_TARGETED_FSM_NOR_CURRENT_MAX_WTC, MAX_WTC_ONLY, UNKNOWN. Actual certified constituent basis; not reported meal receipts/expanded or universal meals/Working Tax Credit receipts. MAX_WTC_ONLY counts as a no, because Working Tax Credit ended on 5 April 2025 and the assessment is in 2026."

    def formula(person, period, parameters):
        return person.filled_array(SchoolTravelFinancialBasis.UNKNOWN)
