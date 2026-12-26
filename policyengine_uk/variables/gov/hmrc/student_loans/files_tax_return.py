from policyengine_uk.model_api import *


class files_tax_return(Variable):
    value_type = bool
    entity = Person
    label = "Files a Self Assessment tax return"
    documentation = "Set this for a person who files a return for a reason the model can't see."
    definition_period = YEAR
