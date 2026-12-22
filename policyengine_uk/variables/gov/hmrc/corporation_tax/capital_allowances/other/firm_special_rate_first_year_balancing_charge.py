from policyengine_uk.model_api import *


class firm_special_rate_first_year_balancing_charge(Variable):
    value_type = float
    entity = Firm
    label = "Firm balancing charge on special rate plant that had the 50% first-year allowance"
    documentation = (
        "Balancing charge on a company's disposal of special rate plant and "
        "machinery that had the 50% first-year allowance: half the disposal "
        "value where the whole cost had it (Capital Allowances Act 2001 "
        "s.59B(3), and Finance Act 2021 s.13 for the SR allowance), charged "
        "outside the pool and on top of any other balancing charge. The "
        "other half reduces the special rate pool's disposal receipts "
        "(s.59B(4)); special rate pool disposals are not modelled. Companies "
        "only."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2001/2/section/59B",
        "https://www.legislation.gov.uk/ukpga/2021/26/section/13",
    )

    def formula(firm, period, parameters):
        share = parameters(
            period
        ).gov.hmrc.corporation_tax.capital_allowances.other.special_rate_first_year_balancing_charge_share
        proceeds = max_(
            firm("firm_disposal_proceeds_special_rate_first_year", period), 0
        )
        return share * proceeds
