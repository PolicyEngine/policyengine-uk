from policyengine_uk.model_api import *
from policyengine_uk.utils.pip import adp_award_category, with_descriptors
from policyengine_uk.variables.gov.dwp.pip.pip import PIPCategory


class adp_mobility(Variable):
    label = "Adult Disability Payment mobility component"
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = "https://www.legislation.gov.uk/ssi/2022/54/regulation/34"

    def formula(person, period, parameters):
        adp = parameters(period).gov.social_security_scotland.adult_disability_payment
        p = adp.mobility
        category_variable = "adp_mobility_category"
        category = adp_award_category(
            person, period, p.points_thresholds, "m", category_variable
        )
        category = with_descriptors(
            person,
            period,
            p.points_thresholds,
            "m",
            category,
            adp_category=category_variable,
            daily_thresholds=adp.daily_living.points_thresholds,
        )
        enhanced = category == PIPCategory.ENHANCED.index
        standard = category == PIPCategory.STANDARD.index
        weekly = select([enhanced, standard], [p.enhanced, p.standard])
        return where(person("uses_adp", period), weekly * WEEKS_IN_YEAR, 0)
