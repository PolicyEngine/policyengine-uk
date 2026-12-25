from policyengine_uk.model_api import *
from policyengine_uk.utils.disability_overlap import pays_adp
from policyengine_uk.utils.pip import pip_category
from policyengine_uk.utils.supplied_inputs import supplied_by
from policyengine_uk.variables.gov.dwp.pip.pip import PIPCategory


class adp_mobility(Variable):
    label = "Adult Disability Payment mobility component"
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = "https://www.legislation.gov.uk/ssi/2022/54/regulation/34"

    def formula(person, period, parameters):
        p = parameters(
            period
        ).gov.social_security_scotland.adult_disability_payment.mobility
        category_variable = "adp_mobility_category"
        if supplied_by(person, category_variable, period):
            category = person(category_variable, period)
            enhanced = category == PIPCategory.ENHANCED
            standard = category == PIPCategory.STANDARD
        else:
            category = pip_category(
                person, period, p.points_thresholds, "m", include_current_category=True
            )
            enhanced = category == PIPCategory.ENHANCED.index
            standard = category == PIPCategory.STANDARD.index
        weekly = select([enhanced, standard], [p.enhanced, p.standard])
        return where(pays_adp(person, period), weekly * WEEKS_IN_YEAR, 0)
