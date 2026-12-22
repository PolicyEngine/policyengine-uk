from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_other_hmrc_charges(Variable):
    value_type = float
    entity = Firm
    label = "Firm income tax and inheritance tax charges"
    documentation = (
        "Charges to income tax or inheritance tax that fall on the firm, "
        "not on a person: the registered pension scheme charges where the "
        "firm is the sponsoring employer paid by the scheme (the "
        "unauthorised payments charge and surcharge, for which it is "
        "liable, and the authorised surplus payments charge, which the "
        "scheme administrator deducts before paying it) or where it is the "
        "scheme administrator (the scheme sanction and de-registration "
        "charges), and inheritance tax on a close company's transfers, for "
        "which the company is primarily liable. Each is 0 unless the firm "
        "supplies the payments or the tax."
    )
    definition_period = YEAR
    unit = GBP
    adds = [
        "firm_unauthorised_payments_charge",
        "firm_unauthorised_payments_surcharge",
        "firm_authorised_surplus_payments_charge",
        "firm_scheme_sanction_charge",
        "firm_pension_scheme_deregistration_charge",
        "firm_close_company_transfer_inheritance_tax",
    ]
