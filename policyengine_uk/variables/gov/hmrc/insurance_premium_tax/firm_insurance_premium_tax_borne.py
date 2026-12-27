from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_insurance_premium_tax_borne(Variable):
    value_type = float
    entity = Firm
    label = "Insurance premium tax borne by the firm"
    documentation = (
        "Insurance premium tax in the price of the firm's insurance: its "
        "premiums, net of tax, at the standard and higher rates (Finance "
        "Act 1994 s.51), day-weighted over the fiscal year. The insurer is "
        "liable (s.52) and the firm bears the tax through the premium, so "
        "this is not in firm_tax or firm_only_tax: it is a term of "
        "firm_borne_tax. The insurer's liability is not modelled as well. "
        "Negative inputs count as 0."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Finance Act 1994, section 51",
            href="https://www.legislation.gov.uk/ukpga/1994/9/section/51",
        ),
        dict(
            title="Finance Act 1994, section 52",
            href="https://www.legislation.gov.uk/ukpga/1994/9/section/52",
        ),
    ]

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.insurance_premium_tax.rate
        standard = max_(firm("firm_ipt_standard_rate_premiums", period), 0)
        higher = max_(firm("firm_ipt_higher_rate_premiums", period), 0)
        return standard * p.standard + higher * p.higher
