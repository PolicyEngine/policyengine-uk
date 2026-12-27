from policyengine_uk.model_api import *


class firm_sncp_employees_work_in_great_britain(Variable):
    value_type = bool
    entity = Firm
    label = "Firm in Northern Ireland whose neonatal care pay is for employees in Great Britain"
    documentation = (
        "Whether the neonatal care pay weeks (firm_sncp_weeks) of a firm "
        "whose firm_region is Northern Ireland are for employees who work in "
        "Great Britain. Statutory neonatal care pay is not available to "
        "employees who work in Northern Ireland, so without this such a firm "
        "pays none. Not read for a firm in Great Britain, which leaves any "
        "employees who work in Northern Ireland out of firm_sncp_weeks. "
        "Defaults to False."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = False
    reference = [
        dict(
            title="HMRC Statutory Payments Manual SPM167100",
            href="https://www.gov.uk/hmrc-internal-manuals/statutory-payments-manual/spm167100",
        ),
    ]
