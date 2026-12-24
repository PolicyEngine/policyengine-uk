from policyengine_uk.model_api import *


class dependants_grants_contribution(Variable):
    value_type = float
    entity = Person
    label = "Household contribution to the grants for dependants"
    documentation = (
        "The amount by which household income above the threshold reduces a "
        "student's grants for dependants: £1 for each complete £8.73, up to "
        "£6,210. It reduces Adult Dependants' Grant first and Childcare Grant "
        "second. The law then takes any remainder from Parents' Learning "
        "Allowance, the long courses loan and Travel Grant, which the model "
        "does not do. The £6,210 "
        "limit also covers the contribution to the maintenance loan. The "
        "model applies the limit to this contribution alone, so it can take "
        "too much when household income is above about £64,000. It does not "
        "share the contribution between two students in one couple."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2011/1986/schedule/4",
        "https://www.legislation.gov.uk/uksi/2011/1986/regulation/103",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.dfe.dependants_grants.contribution
        income = person("dependants_grants_household_income", period)
        # Work in whole pence: float32 income can fall just short of a
        # complete step.
        excess_pence = max_(
            round_(income.astype("float64") * 100) - round_(p.income_threshold * 100),
            0,
        )
        contribution = excess_pence // round_(p.income_per_pound * 100)
        return min_(contribution, p.maximum)
