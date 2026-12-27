from policyengine_uk.model_api import *


class firm_notice_leavers(Variable):
    value_type = float
    entity = Firm
    label = "Employees given statutory notice by the firm"
    documentation = (
        "Number of employees the firm dismisses with notice in the year (ERA 1996 "
        "s.86(1); Employment Rights (Northern Ireland) Order 1996 Art. 118(1)). Used "
        "by the memo firm_statutory_notice_pay. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "person"
    reference = (
        "https://www.legislation.gov.uk/ukpga/1996/18/section/86",
        "https://www.legislation.gov.uk/nisi/1996/1919/article/118",
    )
