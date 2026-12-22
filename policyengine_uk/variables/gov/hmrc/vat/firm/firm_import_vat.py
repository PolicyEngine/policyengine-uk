from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_import_vat(Variable):
    label = "Import VAT"
    documentation = (
        "VAT charged on the firm's imports of goods (VATA 1994 s.1(1)(c)): "
        "the standard rate times firm_imports_standard_rated plus the "
        "reduced rate times firm_imports_reduced_rated. The firm pays it at "
        "the border, or, if registered, may account for it on its return by "
        "postponed VAT accounting; the amount is the same either way, so the "
        "route is not modelled. It is added to "
        "firm_vat_liability_if_registered, and to firm_vat for a firm that "
        "is not registered, and counts as input tax (firm_vat_input_tax) "
        "for a registered firm under normal accounting, recovered under the "
        "partial exemption rules. A member of the flat rate scheme does not "
        "recover it (VAT Notice 733 para 2.4) and, from 1 June 2022, pays "
        "postponed import VAT outside the flat rate (para 6.5); before then "
        "it included postponed imports in its flat rate turnover instead, "
        "which is not modelled. The value includes customs duty as supplied, "
        "so a reform of firm_customs_duty does not move it. With both inputs "
        "at their default of 0 it is 0."
    )
    entity = Firm
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1994/23/section/1",
        "https://www.legislation.gov.uk/ukpga/1994/23/section/21",
        "https://www.gov.uk/guidance/check-when-you-can-account-for-import-vat-on-your-vat-return",
        "https://www.gov.uk/guidance/flat-rate-scheme-for-small-businesses-vat-notice-733--2",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.vat
        standard = max_(firm("firm_imports_standard_rated", period), 0)
        reduced = max_(firm("firm_imports_reduced_rated", period), 0)
        return standard * p.standard_rate + reduced * p.reduced_rate
