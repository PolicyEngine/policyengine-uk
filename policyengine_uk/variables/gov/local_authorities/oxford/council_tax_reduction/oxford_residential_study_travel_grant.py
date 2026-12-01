from policyengine_uk.model_api import *


class oxford_residential_study_travel_grant(Variable):
    value_type = float
    entity = Person
    label = "Part of Travel Grant for residential study away"
    documentation = (
        "Amount of the Travel Grant paid for residential study away from the "
        "student's normal place of study or for maintaining a home away from "
        "it. Oxford deducts this part from Travel Grant. Enter zero for "
        "daily travel from home, including to an overseas placement."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.oxford.gov.uk/council-tax-reduction/council-tax-reduction-scheme-2026-27/3#annex8"
