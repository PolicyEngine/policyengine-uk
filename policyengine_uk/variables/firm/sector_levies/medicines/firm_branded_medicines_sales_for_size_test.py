from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_branded_medicines_sales_for_size_test(Variable):
    value_type = float
    entity = Firm
    label = "Branded medicines sales for the small company tests"
    documentation = (
        "Net NHS sales of branded medicines tested against the £6m small "
        "company threshold of VPAG and the £6m small supplier threshold of "
        "the statutory scheme (SI 2018/345 reg 3(6) and Sch 2). Both schemes "
        "test the previous year's sales (or, for the statutory scheme, the "
        "previous accounting period's total net sales income from all "
        "presentations); by default the model uses the current year's newer, "
        "older and new active substance sales as a proxy. Supply this "
        "variable to use the previous year's figure instead."
    )
    definition_period = YEAR
    unit = GBP

    def formula(firm, period, parameters):
        return (
            max_(firm("firm_nhs_sales_newer_medicines", period), 0)
            + max_(firm("firm_nhs_sales_older_medicines", period), 0)
            + max_(firm("firm_nhs_sales_new_active_substances", period), 0)
        )
