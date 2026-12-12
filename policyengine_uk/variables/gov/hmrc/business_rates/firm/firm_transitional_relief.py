from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm
from policyengine_uk.utils.firm_business_rates import (
    characteristics,
    total_over_properties,
    transitional_bills,
)


class firm_transitional_relief(Variable):
    value_type = float
    entity = Firm
    label = "Transitional relief of the firm after a business rates revaluation"
    documentation = (
        "Limits how fast a property's bill rises after the 2023 and 2026 "
        "revaluations. It needs firm_rateable_value_march_2023 or "
        "firm_rateable_value_march_2026, and is 0 without them. "
        "England: the bill before other reliefs rises by at most a "
        "percentage a year, set by size, plus inflation (SI 2022/1403 and SI "
        "2026/81 regs 7 to 12); occupied retail, hospitality and leisure "
        "property rises by inflation only in 2027-28 and 2028-29 (announced). "
        "The 2026 cap ends for good once the capped bill passes the ordinary "
        "bill with the 1p supplement. "
        "Scotland: the bill before other reliefs is at most a multiple of "
        "the bill before the revaluation (SSI 2023/31, 2024/5, 2025/39 and "
        "2026/70; circular 7/2026 for 2027-28 and 2028-29, announced). "
        "Wales: the bill after other reliefs is cut by 67% of its rise at "
        "the revaluation in the first year and 34% in the second, if it rose "
        "by more than £300 (WSI 2022/1350 and 2025/1371). "
        "Northern Ireland has no scheme. The value on 1 April of the "
        "revaluation year is the present one; later changes of value, splits "
        "and mergers, part-occupied property and the 15% cap for licensed "
        "self-catering property in Scotland are not modelled."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        "https://www.legislation.gov.uk/uksi/2022/1403/regulation/10",
        "https://www.legislation.gov.uk/uksi/2026/81/regulation/10",
        "https://www.legislation.gov.uk/ssi/2025/39/regulation/9",
        "https://www.legislation.gov.uk/ssi/2026/70/regulation/9",
        "https://www.legislation.gov.uk/wsi/2022/1350/made",
        "https://www.legislation.gov.uk/wsi/2025/1371/made",
    ]

    def formula(firm, period, parameters):
        bills = transitional_bills(firm, period, parameters)
        return total_over_properties(
            characteristics(firm, period), bills.cap_relief + bills.wales_relief
        )
