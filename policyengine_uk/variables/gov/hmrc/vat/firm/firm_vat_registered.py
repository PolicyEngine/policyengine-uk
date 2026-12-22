from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_vat_registered(Variable):
    label = "Registered for VAT"
    documentation = (
        "Whether the firm is registered for VAT: its turnover for the "
        "registration test (firm_vat_registration_turnover) in the year "
        "exceeds the registration threshold, or it registers voluntarily. "
        "A member of the agricultural flat rate scheme "
        "(firm_agricultural_flat_rate_scheme_member) is not registered: "
        "its farming supplies are disregarded (VATA 1994 s.54(2)) and its "
        "other supplies are under the threshold. "
        "The test uses the year's turnover and the threshold in force on 30 "
        "April of the year (so 2024 uses the £90,000 threshold from 1 April "
        "2024), not a rolling 12-month look-back."
    )
    entity = Firm
    definition_period = YEAR
    value_type = bool
    reference = (
        "https://www.legislation.gov.uk/ukpga/1994/23/schedule/1/paragraph/1",
        "https://www.legislation.gov.uk/ukpga/1994/23/section/54",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.vat.registration
        turnover = firm("firm_vat_registration_turnover", period)
        voluntary = firm("firm_vat_voluntarily_registered", period)
        farmer = firm("firm_agricultural_flat_rate_scheme_member", period)
        return ((turnover > p.threshold) | voluntary) & ~farmer
