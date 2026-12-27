from policyengine_uk.model_api import *


class firm_notice_average_service_years(Variable):
    value_type = float
    entity = Firm
    label = "Average continuous employment of employees given notice"
    documentation = (
        "Average years of continuous employment of firm_notice_leavers at the date "
        "notice is given. firm_statutory_notice_pay turns it into statutory weeks of "
        "notice under ERA 1996 s.86(1). Using one average for all leavers is an "
        "approximation. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "year"
    reference = (
        "https://www.legislation.gov.uk/ukpga/1996/18/section/86",
        "https://www.legislation.gov.uk/nisi/1996/1919/article/118",
    )
