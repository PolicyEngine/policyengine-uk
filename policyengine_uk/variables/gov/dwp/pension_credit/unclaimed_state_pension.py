from policyengine_uk.model_api import *


class unclaimed_state_pension(Variable):
    label = "State Pension not claimed"
    documentation = (
        "The yearly State Pension this person would get if they claimed it "
        "now, but has not claimed, for example because they are putting it "
        "off to get more later. Include any increase for the time already "
        "put off. If a lump sum election remains available, also enter the "
        "annual pension without that increase in pension_credit_lump_sum_pension. "
        "For protection after tax credit closure enter pension_credit_protected_weeks. "
        "The person receives none of it, so it is not part of "
        "state_pension or of household income. Pension Credit counts it as "
        "income in Great Britain. State Pension the person does receive belongs in "
        "state_pension_reported."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    uprating = "gov.economic_assumptions.indices.triple_lock"
    reference = "https://www.legislation.gov.uk/uksi/2002/1792/regulation/18"
