from policyengine_uk.model_api import *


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
    unit = "week"
    default_value = 0
