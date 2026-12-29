from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_aml_regulated_share(Variable):
    value_type = float
    entity = Firm
    label = "Share of the levy year the firm carried on a regulated business"
    documentation = (
        "Share of the financial year from 1 April in which the firm carried "
        "on a regulated business, that is, was a relevant person under the "
        "Money Laundering Regulations 2017 (Finance Act 2022 s.65): 1 for a "
        "firm regulated all year, 0 for one never regulated. The economic "
        "crime levy is reduced proportionately for a part year (s.54(3)); the "
        "Act gives no method, so the share is the firm's own figure, for "
        "example days regulated over days in the year. Defaults to 0. Values "
        "are clipped to between 0 and 1."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "/1"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2022/3/section/54",
        "https://www.legislation.gov.uk/ukpga/2022/3/section/65",
    )
