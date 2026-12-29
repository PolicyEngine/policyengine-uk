from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_economic_crime_levy(Variable):
    value_type = float
    entity = Firm
    label = "Economic crime levy on the firm"
    documentation = (
        "Economic crime (anti-money laundering) levy charged for the "
        "financial year from 1 April on a person carrying on a regulated "
        "business (Finance Act 2022 s.54): firm_aml_regulated_share, clipped "
        "to between 0 and 1, times the amount for the band of "
        "firm_economic_crime_levy_uk_revenue under "
        "gov.hmrc.economic_crime_levy.amount. Bands are 'more than X but not "
        "more than Y' (s.55(1)), so revenue of exactly £36 million is in band "
        "A. Amounts change on 1 April and are read once a year, at 30 April. "
        "The levy for a year is paid by 30 September after it ends (Economic "
        "Crime (Anti-Money Laundering) Levy Regulations 2022 regs 9 and 13, "
        "for HMRC and the Gambling Commission), so cash lags this liability by "
        "a year. A firm row is one legal person: the Act has no group rule, so "
        "a group supplies one row per regulated entity, or the result is "
        "wrong. s.54(3) reduces the amount 'proportionately' for a part year "
        "without a method; the share is the firm's figure. Households pay "
        "nothing like it. Not modelled: years before 2022-23 (0). Negative "
        "inputs count as 0."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2022/3/section/54",
        "https://www.legislation.gov.uk/ukpga/2022/3/section/55",
        "https://www.legislation.gov.uk/ukpga/2022/3/section/66",
        "https://www.legislation.gov.uk/ukpga/2026/11/section/113",
        "https://www.legislation.gov.uk/uksi/2022/269/made",
    )

    def formula_2022(firm, period, parameters):
        amount = parameters(period).gov.hmrc.economic_crime_levy.amount
        share = clip(firm("firm_aml_regulated_share", period), 0, 1)
        revenue = max_(firm("firm_economic_crime_levy_uk_revenue", period), 0)
        return share * amount.calc(revenue, right=True)
