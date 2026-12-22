from policyengine_uk.model_api import *


class firm_super_deduction_balancing_charge(Variable):
    value_type = float
    entity = Firm
    label = "Firm balancing charge on plant that had the super-deduction"
    documentation = (
        "Balancing charge on a company's disposal of plant and machinery "
        "that had the super-deduction (Finance Act 2021 s.12): the relevant "
        "proportion of the disposal value, times 1.3 in a period ending "
        "before 1 April 2023. Each firm's year runs April to March, so the "
        "day-weighted factor for a period straddling 1 April 2023 (s.12(7)) "
        "never arises. Charged outside the pool and on top of any other "
        "balancing charge. Companies only."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = "https://www.legislation.gov.uk/ukpga/2021/26/section/12"

    def formula(firm, period, parameters):
        factor = parameters(
            period
        ).gov.hmrc.corporation_tax.capital_allowances.other.super_deduction_balancing_charge_factor
        proceeds = max_(firm("firm_disposal_proceeds_super_deduction", period), 0)
        return factor * proceeds
