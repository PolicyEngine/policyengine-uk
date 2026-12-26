import numpy as np

from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import whole_pence


class adult_dependants_grant(Variable):
    value_type = float
    entity = Person
    label = "Adult Dependants' Grant"
    documentation = (
        "Student Finance England Adult Dependants' Grant. "
        "For care leavers apply the dependant income taper then the household contribution. "
        "For other eligible students the model pays the maximum."
    )
    definition_period = YEAR
    quantity_type = FLOW
    unit = GBP
    defined_for = "adult_dependants_grant_eligible"
    reference = (
        "https://www.legislation.gov.uk/uksi/2011/1986/regulation/47/2026-08-01",
        "https://www.legislation.gov.uk/uksi/2011/1986/regulation/103/2026-08-01",
        "https://www.legislation.gov.uk/uksi/2011/1986/schedule/4/2026-08-01",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.dfe.adult_dependants_grant
        taper = p.taper
        dependants = person("adult_dependants_grant_dependants_income", period)
        reduction = max_(0, dependants - taper.disregard) * taper.rate
        # Reg 103 applies the Part 8 contribution to this grant first.
        household = person("adult_dependants_grant_household_income", period)
        excess = max_(0, whole_pence(household) - whole_pence(taper.threshold))
        contribution = np.floor(excess / whole_pence(taper.step))
        return where(
            person("maintenance_loan_care_leaver", period),
            max_(0, p.maximum - reduction - contribution),
            p.maximum,
        )
