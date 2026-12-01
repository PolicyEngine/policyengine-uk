from policyengine_uk.model_api import *


class is_liable_for_high_income_child_benefit_charge(Variable):
    value_type = bool
    entity = Person
    label = "Liable for the High Income Child Benefit Charge"
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/ukpga/2003/1/section/681B"
    documentation = (
        "Adjusted net income exceeds the threshold and the person is liable "
        "for at least one Child Benefit amount under condition A or B."
    )

    def formula(person, period, parameters):
        threshold = parameters(
            period
        ).gov.hmrc.income_tax.charges.CB_HITC.phase_out_start
        return (person("adjusted_net_income", period) > threshold) & (
            person("child_benefit_amount_in_charge", period) > 0
        )
