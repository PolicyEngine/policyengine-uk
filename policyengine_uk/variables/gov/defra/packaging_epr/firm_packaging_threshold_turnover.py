from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_packaging_threshold_turnover(Variable):
    value_type = float
    entity = Firm
    label = "Firm turnover for the packaging EPR large producer test"
    documentation = (
        "Turnover tested against the large producer turnover threshold for "
        "packaging extended producer responsibility. In law (SI 2024/1332 "
        "reg 24(1)(a) with reg 60(1)(b)) it is the Companies Act 2006 s.539 "
        "turnover for the last financial year that ended before 7 April two "
        "years before the model year in respect of which audited accounts "
        "are available; GOV.UK guidance describes the test one "
        "year later. The model reads no earlier year: the default is "
        "firm_turnover of the model year, a stand-in. Supply this where the "
        "turnover of the year the law tests is known. Turnover within about "
        "6p above the £2 million threshold reads as at the threshold, so "
        "the firm is not large: set firm_is_large_packaging_producer "
        "directly for such a firm."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2024/1332/regulation/24",
        "https://www.legislation.gov.uk/uksi/2024/1332/regulation/60",
        "https://www.gov.uk/guidance/extended-producer-responsibility-for-packaging-who-is-affected-and-what-to-do",
    )

    def formula(firm, period, parameters):
        return firm("firm_turnover", period)
