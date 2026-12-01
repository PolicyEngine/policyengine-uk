from policyengine_uk.model_api import *
from policyengine_uk.utils.dates import first_day_after_months_beginning_with


class uc_bsp_countable_capital(Variable):
    value_type = float
    entity = Person
    label = "Countable Bereavement Support Payment capital for Universal Credit"
    documentation = (
        "Retained qualifying bereavement capital after the 12-month disregard. "
        "A payment enters the calculation when the person receives it."
    )
    definition_period = YEAR
    unit = GBP
    quantity_type = STOCK
    reference = "https://www.legislation.gov.uk/uksi/2013/376/schedule/10/paragraph/20"

    def formula_2017(person, period, parameters):
        p = parameters(period).gov.dwp.universal_credit.means_test.capital
        retained = max_(0, person("uc_bsp_capital", period))
        receipt = person("uc_bsp_capital_receipt_date", period)
        assessed = person.benunit("uc_bsp_capital_assessment_date", period)
        assessed = where(assessed == 0, period.start.year * 10000 + 1006, assessed)
        expires = first_day_after_months_beginning_with(receipt, p.bsp_disregard_months)
        return where((receipt == 0) | (assessed >= expires), retained, 0)
