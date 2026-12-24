from policyengine_uk.model_api import *
from policyengine_uk.utils.pip import pip_category
from policyengine_uk.utils.supplied_inputs import rows_supplied_by
from policyengine_uk.variables.gov.dwp.pip.pip import PIPCategory


class adp_daily_living(Variable):
    label = "Adult Disability Payment daily living component"
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = "https://www.legislation.gov.uk/ssi/2022/54/regulation/34"

    def formula(person, period, parameters):
        p = parameters(
            period
        ).gov.social_security_scotland.adult_disability_payment.daily_living
        category_variable = "adp_daily_living_category"
        # A household given no Adult Disability Payment category keeps its
        # Personal Independence Payment evidence.
        own = rows_supplied_by(person, category_variable, period)
        category = person(category_variable, period)
        evidence = pip_category(
            person, period, p.points_thresholds, "dl", include_current_category=True
        )
        enhanced = where(
            own,
            category == PIPCategory.ENHANCED,
            evidence == PIPCategory.ENHANCED.index,
        )
        standard = where(
            own,
            category == PIPCategory.STANDARD,
            evidence == PIPCategory.STANDARD.index,
        )
        weekly = select([enhanced, standard], [p.enhanced, p.standard])
        return where(person("uses_adp", period), weekly * WEEKS_IN_YEAR, 0)
