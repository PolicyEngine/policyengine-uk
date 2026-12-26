from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import is_supplied_input
from policyengine_uk.utils.statutory_parental_pay import weeks_worked_out


class maternity_allowance(Variable):
    label = "Maternity Allowance"
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP

    reference = "https://www.legislation.gov.uk/ukpga/1992/4/section/35"
    documentation = (
        "An earlier year's allowance is presumed to overlap a full calculated "
        "maternity pay period. For a different pregnancy or partial overlap, "
        "enter only the allowance due for non-overlapping weeks this year."
    )

    def formula(person, period, parameters):
        reported = person("maternity_allowance_reported", period)
        if not reported.any() or is_supplied_input(
            person, "maternity_allowance_reported", period, reported
        ):
            return reported
        maximum = parameters(period).gov.hmrc.statutory_maternity_pay.maximum_weeks
        weeks = weeks_worked_out(person, "statutory_maternity_pay", period, parameters)
        return where(weeks >= maximum.earnings_related + maximum.later, 0, reported)
