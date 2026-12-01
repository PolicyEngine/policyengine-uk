from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax import IncomeTaxPrecision


class employment_income_before_lsr(IncomeTaxPrecision):
    value_type = float
    entity = Person
    label = "employment income before labour supply responses"
    unit = GBP
    definition_period = YEAR
    uprating = "gov.economic_assumptions.indices.obr.average_earnings"
