from policyengine_uk.model_api import *


class FirmLegalForm(Enum):
    COMPANY = "Company"
    SOLE_TRADER = "Sole trader"
    PARTNERSHIP = "Partnership"
    OTHER = "Other"


class firm_legal_form(Variable):
    value_type = Enum
    entity = Firm
    label = "Firm legal form"
    documentation = (
        "Legal form of the business: a company, a sole trader, a partnership "
        "or another form. OTHER holds public bodies and non-profit bodies "
        "that are not companies (central government, local authorities, "
        "unincorporated associations, trusts). The model charges no tax on "
        "their profits."
    )
    definition_period = YEAR
    hidden_input = True
    possible_values = FirmLegalForm
    default_value = FirmLegalForm.COMPANY
