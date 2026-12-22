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
        "2024), not a rolling 12-month look-back. A firm flagged "
        "firm_liable_to_be_vat_registered_last_year stays registered while its "
        "turnover is above the deregistration threshold. The year's turnover "
        "stands in for the forward-looking test of the next year's supplies. A "
        "flagged firm at or below that threshold is treated as cancelling its "
        "registration, although cancellation is on request; set "
        "firm_vat_voluntarily_registered for one that stays. Not modelled: the "
        "exclusion where supplies fall because the firm stops or suspends "
        "trading (para 4(2)), the capital assets disregard (para 4(3)) for "
        "any capital asset sale other than firm_flat_rate_capital_goods_sales, "
        "which is supplied apart from turnover, and the entry test in para "
        "1(3), which cannot bind on a single year's turnover while the "
        "deregistration threshold is below the registration threshold."
    )
    entity = Firm
    definition_period = YEAR
    value_type = bool
    reference = (
        "https://www.legislation.gov.uk/ukpga/1994/23/schedule/1/paragraph/1",
        "https://www.legislation.gov.uk/ukpga/1994/23/schedule/1/paragraph/4",
        "https://www.legislation.gov.uk/ukpga/1994/23/section/54",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.vat.registration
        turnover = firm("firm_vat_registration_turnover", period)
        voluntary = firm("firm_vat_voluntarily_registered", period)
        stays_liable = firm("firm_liable_to_be_vat_registered_last_year", period) & (
            turnover > p.deregistration_threshold
        )
        farmer = firm("firm_agricultural_flat_rate_scheme_member", period)
        return ((turnover > p.threshold) | voluntary | stays_liable) & ~farmer
