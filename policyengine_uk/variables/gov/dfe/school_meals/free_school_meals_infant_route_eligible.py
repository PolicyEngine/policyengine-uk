from policyengine_uk.model_api import *


class free_school_meals_infant_route_eligible(Variable):
    """Eligibility through the enumerated infant-year-group statutory route only.

    All school-meals facts describe the same assessed school at the month's start.
    False can reflect missing facts or another route outside this component.
    This flag does not calculate meal receipt, value or cash income.
    """

    value_type = bool
    entity = Person
    definition_period = MONTH
    default_value = False
    label = "Eligible through England's infant free-school-lunch route"
    reference = (
        "https://www.legislation.gov.uk/ukpga/1996/56/section/512ZB",
        "https://www.legislation.gov.uk/ukpga/1996/56/section/512B",
        "https://www.legislation.gov.uk/ukpga/2014/6/section/106/enacted",
        "https://www.legislation.gov.uk/uksi/2014/889/article/7",
    )

    def formula_2014_09_01(person, period, parameters):
        p = parameters(period).gov.dfe.school_meals.infant_route
        provider = person("school_meals_provider_type", period)
        majority_age = person("school_meals_year_group_majority_age", period)
        provider_covered = p.providers[provider] > 0
        return (
            person("school_meals_registered_pupil", period)
            & person("school_meals_school_in_england", period)
            & person("school_meals_free_lunch_requested", period)
            & provider_covered
            & (majority_age >= p.year_group_majority_age.minimum)
            & (majority_age <= p.year_group_majority_age.maximum)
        )
