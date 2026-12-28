from policyengine_uk.model_api import *


class firm_petroleum_revenue_tax_repayment(Variable):
    value_type = float
    entity = Firm
    label = "Firm petroleum revenue tax repayment"
    documentation = (
        "The supplied repayment of earlier periods' petroleum revenue tax "
        "from carrying back an oil field loss "
        "(firm_petroleum_revenue_tax_carry_back_repayment), not below nil. "
        "Amount supplied: no rule is applied. It reduces the firm's tax for "
        "the year, like the repayments of earlier years' corporation tax. The "
        "charge itself is not modelled: its rate is 0% for chargeable periods "
        "ending after 31 December 2015, and the model has no charge for "
        "periods up to that date."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1975/22/section/7",
        "https://www.legislation.gov.uk/ukpga/2016/24/section/140",
    )

    def formula(firm, period, parameters):
        return max_(firm("firm_petroleum_revenue_tax_carry_back_repayment", period), 0)
