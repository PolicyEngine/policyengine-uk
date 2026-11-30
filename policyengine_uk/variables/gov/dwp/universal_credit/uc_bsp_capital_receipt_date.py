from policyengine_uk.model_api import *


class uc_bsp_capital_receipt_date(Variable):
    value_type = int
    entity = Person
    label = "Receipt date of retained Bereavement Support Payment capital"
    documentation = (
        "Date the initial payment or qualifying transitional lump sum was "
        "received, in YYYYMMDD format. A missing date gives no disregard."
    )
    definition_period = YEAR
    unit = "date"
    reference = "https://www.legislation.gov.uk/uksi/2013/376/schedule/10/paragraph/20"
