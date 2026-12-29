from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_in_small_companies_regime(Variable):
    value_type = bool
    entity = Firm
    label = "Firm is subject to the small companies regime"
    documentation = (
        "Whether the firm is a company subject to the small companies regime "
        "under the Companies Act 2006 s.381: it qualifies as small under "
        "s.382 (two or more of turnover, balance sheet total and employees "
        "within the limits, in two consecutive years) and s.383, and is not "
        "excluded by s.384. Read only by the immigration skills charge size "
        "test. Defaults to False."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/ukpga/2006/46/section/381",
        "https://www.legislation.gov.uk/ukpga/2006/46/section/382",
        "https://www.legislation.gov.uk/ukpga/2006/46/section/384",
    )
