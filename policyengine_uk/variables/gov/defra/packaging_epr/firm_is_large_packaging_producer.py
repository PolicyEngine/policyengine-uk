from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_is_large_packaging_producer(Variable):
    value_type = bool
    entity = Firm
    label = "Firm is a large producer under packaging EPR"
    documentation = (
        "Whether the firm is a large producer, liable for packaging extended "
        "producer responsibility disposal fees: its "
        "firm_packaging_threshold_turnover is more than the turnover "
        "threshold and its firm_packaging_threshold_tonnes is more than the "
        "tonnage threshold (SI 2024/1332 reg 24(1)). Tonnes are measured to "
        "the nearest tonne (reg 24(6)), so the model rounds them first, "
        "and a half rounds up; the regulation does not say. 50.4 tonnes is "
        "50 and 50.5 is 51. Both tests are "
        "'more than', so a firm exactly at a threshold is not large. Amounts "
        "are held to about 12p at £2 million, so turnover within about 6p "
        "above the threshold reads as at it: set this directly for such a "
        "firm. The "
        "company group test (Sch 9), under which every producer in a group "
        "that passes together is large, is not modelled: set this directly "
        "for such a firm. The flag ignores reg 12: from 1 January 2026 a "
        "charity can be a large producer but pays no disposal or "
        "administration fee, while in 2025 reg 12 disapplied the "
        "Regulations from charities entirely. Small producers report but pay "
        "no disposal fee."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2024/1332/regulation/12",
        "https://www.legislation.gov.uk/uksi/2024/1332/regulation/24",
        "https://www.legislation.gov.uk/uksi/2024/1332/schedule/9/paragraph/2",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.defra.packaging_epr.large_producer
        turnover = firm("firm_packaging_threshold_turnover", period)
        # Reg 24(6): tonnes to the nearest tonne. np.round rounds halves to
        # even (50.5 to 50), so round halves up instead.
        tonnes = np.floor(firm("firm_packaging_threshold_tonnes", period) + 0.5)
        return (turnover > p.turnover_threshold) & (tonnes > p.tonnage_threshold)
