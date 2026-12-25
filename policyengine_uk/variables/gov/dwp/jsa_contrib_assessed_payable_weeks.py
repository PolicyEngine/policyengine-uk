from policyengine_uk.model_api import *


class jsa_contrib_assessed_payable_weeks(Variable):
    value_type = int
    entity = Person
    label = "Assessed whole payable weeks of contribution-based Jobseeker's Allowance"
    documentation = (
        "Complete payable benefit weeks in the model year for one assessed "
        "National Insurance entitlement pair, after waiting periods, linked "
        "spells, sanctions and entitlement already used elsewhere. This "
        "supplied count does not infer or reset an entitlement clock. It pays "
        "only in the year it is supplied for: supply a new count for each "
        "later year with payable weeks. A single-year dataset exported from a "
        "simulation holds an earlier year's count as its own: enter that "
        "year's own weeks, zero if none, before using it."
    )
    definition_period = YEAR
    unit = "week"
    default_value = 0

    def formula(person, period, parameters):
        # A year without its own count has none.
        return 0
