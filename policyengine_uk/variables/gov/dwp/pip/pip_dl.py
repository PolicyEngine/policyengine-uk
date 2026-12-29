from policyengine_uk.model_api import *
from policyengine_uk.utils.pip import award_category
from policyengine_uk.variables.gov.dwp.pip.pip import PIPCategory


class pip_dl(Variable):
    label = "PIP (daily living)"
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/387/regulation/5",
        "https://www.legislation.gov.uk/nisr/2016/227/regulation/5",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.dwp.pip
        pip_dl = p.daily_living
        category = award_category(person, period, "dl")
        annual = (
            select(
                [
                    category == PIPCategory.ENHANCED.index,
                    category == PIPCategory.STANDARD.index,
                    category == PIPCategory.NONE.index,
                ],
                [
                    pip_dl.enhanced,
                    pip_dl.standard,
                    0,
                ],
            )
            * WEEKS_IN_YEAR
        )
        # No one may claim PIP below the minimum age (SI 2013/387 reg 5(1); NI
        # SR 2016/227 reg 5(1)). Adult Disability Payment replaces PIP for the
        # people in Scotland whom uses_adp covers.
        gets_pip = (person("age", period) >= p.min_age) & ~person("uses_adp", period)
        return where(gets_pip, annual, 0)
