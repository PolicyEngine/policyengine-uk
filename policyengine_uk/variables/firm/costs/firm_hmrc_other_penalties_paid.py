from policyengine_uk.model_api import *


class firm_hmrc_other_penalties_paid(Variable):
    value_type = float
    entity = Firm
    label = "Other HMRC penalties the firm paid"
    documentation = (
        "An amount supplied by the firm, not a computed rule: HMRC penalties "
        "set by behaviour or up to a maximum: errors in returns, failure to "
        "notify, employment intermediary reports, customs civil penalties and "
        "fulfilment house penalties. The law sets the sum case by case or "
        "only caps it, so no rate is applied and a maximum is not used. Leave "
        "out the HMRC penalties with their own rows, and interest. A term of "
        "firm_penalties_and_awards through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    default_value = 0
    reference = (
        "https://www.legislation.gov.uk/ukpga/2007/11/schedule/24",
        "https://www.legislation.gov.uk/ukpga/2008/9/schedule/41",
        "https://www.legislation.gov.uk/ukpga/2003/14/section/26",
        "https://www.legislation.gov.uk/ukpga/2017/32/section/55",
    )
