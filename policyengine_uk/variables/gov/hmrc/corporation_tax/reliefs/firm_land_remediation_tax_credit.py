from policyengine_uk.model_api import *


class firm_land_remediation_tax_credit(Variable):
    value_type = float
    entity = Firm
    label = "Firm land remediation tax credit"
    documentation = (
        "Land remediation tax credit paid to the company: 16% of its "
        "qualifying land remediation loss (CTA 2009 s.1151 and s.1154). It "
        "is not income of the company for any tax purpose (s.1156), so it is "
        "paid out like the SME R&D payable credit rather than taken off "
        "corporation tax. HMRC may set it against the company's corporation "
        "tax or hold it back for unpaid PAYE and National Insurance "
        "(s.1155); neither is modelled."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1151",
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1154",
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1156",
    )

    def formula(firm, period, parameters):
        rate = parameters(
            period
        ).gov.hmrc.corporation_tax.reliefs.land_remediation.tax_credit_rate
        return rate * firm("firm_land_remediation_loss", period)
