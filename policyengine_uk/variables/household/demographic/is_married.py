from policyengine_uk.model_api import *
from policyengine_uk.utils.entered_couples import couple_entry


class is_married(Variable):
    value_type = bool
    entity = BenUnit
    label = "Married"
    documentation = (
        "Whether the benefit unit's couple are married to each other or in a "
        "civil partnership. Datasets supply this from the survey. Without "
        "that input, the calculator presumes every couple is married, since "
        "marriage cannot be told apart from cohabitation."
    )
    definition_period = YEAR

    def formula(benunit, period, parameters):
        # An entry for several years covers each of them.
        given, married = couple_entry(benunit, "is_married", period)
        return where(given, married, benunit("is_couple", period))
