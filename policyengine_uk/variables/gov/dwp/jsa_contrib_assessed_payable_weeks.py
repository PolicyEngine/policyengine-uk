from policyengine_uk.model_api import *
from policyengine_uk.utils.entries_for_one_year import calculate_without_carrying_over


class jsa_contrib_assessed_payable_weeks(Variable):
    value_type = int
    entity = Person
    label = "Assessed whole payable weeks of contribution-based Jobseeker's Allowance"
    documentation = (
        "Complete payable benefit weeks in the model year for one assessed "
        "National Insurance entitlement pair, after waiting periods, linked "
        "spells, sanctions and entitlement already used elsewhere. This "
        "supplied count does not infer or reset an entitlement clock. "
        "Enter any remaining payable weeks for each year. Omitted years "
        "count as zero. A new award on later contribution years also "
        "needs its own entry."
    )
    definition_period = YEAR
    # Core's YAML runner does not use the UK one-year input handler.
    calculate_output = calculate_without_carrying_over
    unit = "week"
    default_value = 0
