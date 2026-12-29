from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_cbam_carbon_price_relief(Variable):
    value_type = float
    entity = Firm
    label = "Carbon price relief on the firm's CBAM imports"
    documentation = (
        "Relief from the carbon border adjustment mechanism for carbon prices "
        "paid abroad on the emissions in the firm's firm_cbam_emissions_* "
        "imports for the whole fiscal year (Finance Act 2026 s.150): "
        "production-based relief, the effective carbon price times the "
        "covered embodied emissions (SI 2026/809 regs 11 to 13), plus "
        "import-based relief for a charge under a recognised foreign import "
        "scheme (SI 2026/1330). Supply it after the cap on each good at that "
        "good's charge (SI 2026/809 reg 4C, inserted by SI 2026/1330): the "
        "model nets relief from the firm's total charge and floors that at "
        "0, so it cannot apply a cap good by good. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2026/11/section/150",
        "https://www.legislation.gov.uk/uksi/2026/809/made",
        "https://www.legislation.gov.uk/uksi/2026/1330/made",
    )
