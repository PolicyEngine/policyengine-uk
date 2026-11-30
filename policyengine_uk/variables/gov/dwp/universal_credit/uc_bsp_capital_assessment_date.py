from policyengine_uk.model_api import *


class uc_bsp_capital_assessment_date(Variable):
    value_type = int
    entity = BenUnit
    label = "Universal Credit assessment date for bereavement capital"
    documentation = (
        "Assessment date in YYYYMMDD format for the annual Universal Credit "
        "capital calculation. Defaults to 6 October of the tax year."
    )
    definition_period = YEAR
    unit = "date"

    def formula(benunit, period, parameters):
        return period.start.year * 10000 + 1006
