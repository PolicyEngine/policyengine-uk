from policyengine_uk.model_api import *


class esa_contrib_use_assessed_award(Variable):
    value_type = bool
    entity = Person
    label = "Work out contributory Employment and Support Allowance from entered facts"
    documentation = (
        "Whether to pay esa_contrib_calculated, worked out from the "
        "esa_contrib_assessed inputs, instead of the reported award. Leave it "
        "off unless the conditions hold for the year. Enter at least 52 "
        "weeks in one phase or 13 assessment weeks then at least 39 in one "
        "group (capped at 52 total), even if a pension reduces payment to "
        "nil. Other entries keep the report. Where either partner has "
        "assessment weeks and the family claims Universal Credit, both keep "
        "theirs. Use reports for part years, "
        "protected awards, changes of rate or Northern Ireland. A positive "
        "report wins with a pension, assessment at age 24 or 25, or work-related "
        "activity from 2017. Otherwise assume one pension and age all year "
        "and no protected component."
    )
    definition_period = YEAR
    default_value = False
