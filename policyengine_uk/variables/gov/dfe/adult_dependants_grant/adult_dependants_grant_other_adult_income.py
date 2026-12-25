from policyengine_uk.model_api import *


class adult_dependants_grant_other_adult_income(Variable):
    value_type = float
    entity = Person
    label = "Other adult dependant income for Adult Dependants' Grant"
    documentation = (
        "Income of a non-partner adult dependant for Adult Dependants' Grant purposes. "
        "Childcare Grant counts it as the dependant's residual income "
        "(regulation 47 of the Education (Student Support) Regulations 2011). "
        "This currently has to be set explicitly in simulations. It counts only "
        "where adult_dependants_grant_has_other_adult_dependant is also set to "
        "true for the student."
    )
    definition_period = YEAR
    unit = GBP
    default_value = 0
    set_input = set_input_dispatch_by_period
