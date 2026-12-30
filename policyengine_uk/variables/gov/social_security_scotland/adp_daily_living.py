from policyengine_uk.model_api import *
from policyengine_uk.utils.pip import pip_category, with_descriptors
from policyengine_uk.utils.supplied_inputs import supplied_by
from policyengine_uk.variables.gov.dwp.pip.pip import PIPCategory


class adp_daily_living(Variable):
    label = "Adult Disability Payment daily living component"
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    documentation = (
        "The model works out this amount only for someone living in Scotland, "
        "from 2022-23. An amount entered for someone living elsewhere means "
        "one still paid after they moved from Scotland."
    )
    reference = "https://www.legislation.gov.uk/ssi/2022/54/regulation/34"

    def formula(person, period, parameters):
        p = parameters(
            period
        ).gov.social_security_scotland.adult_disability_payment.daily_living
        category_variable = "adp_daily_living_category"
        if supplied_by(person, category_variable, period):
            category = person(category_variable, period)
        else:
            category = pip_category(
                person, period, p.points_thresholds, "dl", include_current_category=True
            )
        category = with_descriptors(
            person,
            period,
            parameters,
            p.points_thresholds,
            "dl",
            category,
            adp_category=category_variable,
        )
        enhanced = category == PIPCategory.ENHANCED.index
        standard = category == PIPCategory.STANDARD.index
        weekly = select([enhanced, standard], [p.enhanced, p.standard])
        return where(person("uses_adp", period), weekly * WEEKS_IN_YEAR, 0)
