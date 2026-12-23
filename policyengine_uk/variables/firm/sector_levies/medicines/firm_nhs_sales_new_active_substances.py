from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_nhs_sales_new_active_substances(Variable):
    value_type = float
    entity = Firm
    label = "Net NHS sales of new active substance medicines"
    documentation = (
        "Net NHS sales income in the year from new active substance (NAS) "
        "presentations, which bear no scheme payment: VPAG excludes them from "
        "eligible sales of newer medicines; the statutory scheme exempts them, "
        "with their line extensions, for 36 months from the first marketing "
        "authorisation (SI 2018/345 reg 3(4)(e) and (f)). They count towards "
        "the small company and small supplier tests only. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    default_value = 0
