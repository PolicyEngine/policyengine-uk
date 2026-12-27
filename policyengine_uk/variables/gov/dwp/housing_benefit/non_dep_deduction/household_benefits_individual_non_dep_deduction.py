from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit.non_dep_deduction._non_dependants import (
    non_dependant_weekly_deduction,
)


class household_benefits_individual_non_dep_deduction(Variable):
    value_type = float
    entity = Person
    label = "Housing Benefit individual non-dependent deduction"
    documentation = (
        "For a non-dependant in remunerative work, the council deducts the amount for the band "
        "containing their normal gross weekly income (a couple's joint income "
        "for a claimant or partner of the non-dependant's family); bands "
        "include their lower edge. For a non-dependant outside remunerative work, "
        "including one on Income Support, income-based JSA or income-related "
        "ESA (reg 6(6)), the council deducts the lowest amount."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "housing_benefit_individual_non_dep_deduction_eligible"
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/74",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/55",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/6",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/6",
    )

    def formula(person, period, parameters):
        weekly = non_dependant_weekly_deduction(person, period, parameters)
        return weekly * WEEKS_IN_YEAR
