from policyengine_uk.model_api import *
from policyengine_uk.utils.firm_business_rates import (
    bill_left_before,
    characteristics,
    months_share,
)


class firm_improvement_rates_relief(Variable):
    value_type = float
    entity = Firm
    label = "Improvement relief of the firm"
    documentation = (
        "Improvement relief in England and Wales (LGFA 1988 Schedule 4ZA "
        "paragraph 3): for a year from the completion of qualifying works "
        "the chargeable amount is worked out on the rateable value less G, "
        "the value of the works on the Valuation Office certificate "
        "(firm_improvement_relief_rateable_value), on days before 1 April "
        "2029, while the ratepayer stays in occupation. In Scotland the "
        "Business Growth Accelerator improved-property relief does the same "
        "with the increase in rateable value from the improvement, for 12 "
        "months, in 2023-24 to 2026-27 (SSI 2022/49 regs 10 to 10C) and 2027-28 "
        "as announced in the Scottish Budget 2027-28 (not yet law), with no "
        "occupation condition. The relief is the bill left after "
        "firm_business_rates_main_reliefs times G over the firm's rateable "
        "value and times firm_improvement_relief_months over 12. In law it "
        "comes first (it lowers A in paragraph 1 of Schedule 4ZA, and the "
        "MHCLG order of reliefs puts it first); since the reliefs after it "
        "are shares of the bill, the total is the same, but the model does "
        "not let the lower value move the property into a lower multiplier "
        "or a higher small business relief, which understates the relief "
        "near those thresholds. The cash caps (retail, hospitality and "
        "leisure relief, £110,000) also stop the reliefs commuting exactly. "
        "For a firm with several properties G is taken over the firm's "
        "total rateable value. The Scottish transitional limit formula of "
        "reg 10(5) is not modelled."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1988/41/schedule/4ZA",
        "https://www.gov.uk/apply-for-business-rate-relief/improvement-relief",
        "https://businesswales.gov.wales/non-domestic-rates-improvement-relief",
        "https://www.legislation.gov.uk/ssi/2022/49/data.htm",
        "https://www.gov.uk/government/publications/business-rates-electric-vehicle-charging-points-relief-local-authority-guidance/business-rates-electric-vehicle-charging-points-relief-local-authority-guidance",
    )

    def formula(firm, period, parameters):
        rates = parameters(period).gov.hmrc.business_rates
        facts = characteristics(firm, period)
        rateable_value = firm("firm_rateable_value", period).astype(np.float64)
        improvement = firm("firm_improvement_relief_rateable_value", period)
        value_share = np.clip(
            np.divide(
                improvement,
                rateable_value,
                out=np.zeros_like(rateable_value),
                where=rateable_value > 0,
            ),
            0,
            1,
        )
        share = value_share * months_share(
            firm("firm_improvement_relief_months", period)
        )
        england_or_wales = (
            (facts.england | facts.wales)
            & facts.occupied
            & rates.reliefs.improvement.in_effect
        )
        scotland = (
            facts.scotland
            & rates.scotland.business_growth_accelerator.improvement_in_effect
        )
        eligible = england_or_wales | scotland
        bill = bill_left_before(firm, period, "firm_improvement_rates_relief")
        return where(eligible, bill * share, 0)
