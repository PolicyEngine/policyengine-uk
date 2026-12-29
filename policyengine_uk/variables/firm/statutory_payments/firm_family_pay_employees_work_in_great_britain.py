from policyengine_uk.model_api import *


class firm_family_pay_employees_work_in_great_britain(Variable):
    value_type = bool
    entity = Firm
    label = (
        "Firm in Northern Ireland whose family pay is for employees in Great Britain"
    )
    documentation = (
        "Whether the weeks of a family payment that is not available in "
        "Northern Ireland are for employees who work in Great Britain, for a "
        "firm whose firm_region is Northern Ireland. Two payments read it: "
        "parental bereavement pay (firm_spbp_weeks) in 2020-21 and 2021-22, "
        "before it started in Northern Ireland, and neonatal care pay "
        "(firm_sncp_weeks) from 2025-26. Without it such a firm pays none of "
        "them in those years. Not read for a firm in Great Britain, which "
        "leaves employees who work in Northern Ireland out of those weeks. "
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
        dict(
            title="The Statutory Parental Bereavement Pay (General) (No. 2) Regulations (Northern Ireland) 2023 (SR 2023/155) reg 2",
            href="https://www.legislation.gov.uk/nisr/2023/155/regulation/2",
        ),
    ]
