from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_scheme_sanction_charge(Variable):
    value_type = float
    entity = Firm
    label = "Scheme sanction charge on the firm as scheme administrator"
    documentation = (
        "Scheme sanction charge of 40% on the scheme chargeable payments a "
        "registered pension scheme makes in the tax year "
        "(firm_scheme_chargeable_payments), where the firm is the scheme "
        "administrator (Finance Act 2004 section 240). Where unauthorised "
        "payments charge has been paid on some of the payments, the charge "
        "is reduced by the lesser of 25% of those tax-paid payments "
        "(firm_scheme_chargeable_tax_paid_payments) and the unauthorised "
        "payments charge paid on them "
        "(firm_scheme_chargeable_payments_s208_tax_paid). It is a charge to "
        "income tax, not corporation tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2004/12/section/240"

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.corporation_tax.other_charges.pension_charges
        payments = firm("firm_scheme_chargeable_payments", period)
        tax_paid_payments = firm("firm_scheme_chargeable_tax_paid_payments", period)
        s208_tax_paid = firm("firm_scheme_chargeable_payments_s208_tax_paid", period)
        deduction = min_(
            p.scheme_sanction_charge_deduction_rate * tax_paid_payments,
            s208_tax_paid,
        )
        return max_(p.scheme_sanction_charge_rate * payments - deduction, 0)
