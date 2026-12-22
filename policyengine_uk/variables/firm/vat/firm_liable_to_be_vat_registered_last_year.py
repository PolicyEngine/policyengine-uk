from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_liable_to_be_vat_registered_last_year(Variable):
    label = "Liable to be registered for VAT at the end of the previous year"
    documentation = (
        "Whether the firm was registered for VAT at the end of the previous "
        "year because it was liable to be registered, not only voluntarily. "
        "Such a firm stays registered while its taxable turnover in the year "
        "is above the deregistration threshold (VATA 1994 Sch 1 para 4). "
        "Defaults to false, which tests every firm on the registration "
        "threshold alone."
    )
    entity = Firm
    definition_period = YEAR
    hidden_input = True
    value_type = bool
    default_value = False
    reference = "https://www.legislation.gov.uk/ukpga/1994/23/schedule/1/paragraph/4"
