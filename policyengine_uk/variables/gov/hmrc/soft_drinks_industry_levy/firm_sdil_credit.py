from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_sdil_credit(Variable):
    value_type = float
    entity = Firm
    label = "Soft drinks industry levy credit for exported, lost or destroyed drinks"
    documentation = (
        "Credit for soft drinks industry levy already charged on drinks that "
        "are then exported, or lost or destroyed (Finance Act 2017 s.39; The "
        "Soft Drinks Industry Levy Regulations 2018 reg.15): "
        "firm_sdil_credit_litres_higher_rate and "
        "firm_sdil_credit_litres_lower_rate times the higher and lower rates. "
        "The credit equals the levy charged on those drinks at the time of the "
        "chargeable event (reg.15(6)); the model uses the year's rates, so "
        "drinks charged in an earlier year at another rate are approximated. "
        "It is computed on its own and does not reduce "
        "soft_drinks_industry_levy, which stays the levy charged on what the "
        "firm packages or imports; whether to net it is open. It is in no "
        "total and is not support. With the inputs at their default, 0, it is "
        "0. Not modelled: the s.39(1)(c) credit for flavour concentrates, the "
        "add-back of Case 2 estimates not supported by evidence (reg.16) and "
        "the two-year claim limit. Negative inputs count as 0."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2017/10/section/39",
        "https://www.legislation.gov.uk/uksi/2018/41/part/6",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.soft_drinks_industry_levy.rate
        higher = max_(firm("firm_sdil_credit_litres_higher_rate", period), 0)
        lower = max_(firm("firm_sdil_credit_litres_lower_rate", period), 0)
        return higher * p.higher + lower * p.lower
