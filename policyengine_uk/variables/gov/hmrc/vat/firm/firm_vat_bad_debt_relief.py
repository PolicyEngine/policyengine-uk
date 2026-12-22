from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_vat_bad_debt_relief(Variable):
    label = "VAT bad debt relief"
    documentation = (
        "The VAT chargeable by reference to the outstanding amount of the "
        "firm's qualifying bad debts (VATA 1994 s.36(2)): the VAT fraction "
        "of the standard rate times firm_vat_bad_debts_standard_rated plus "
        "that of the reduced rate times firm_vat_bad_debts_reduced_rated "
        "(VAT Notice 700/18 section 3.7: £605 at 20% gives £100.83). The "
        "rates are this year's, so a debt on a supply made at an earlier "
        "rate is valued at today's. It reduces the liability of a "
        "registered firm (firm_vat_liability_if_registered), under normal "
        "accounting or the flat rate scheme, where a member using the basic "
        "or retailer's turnover method also claims at the VAT fraction "
        "(VAT Notice 733 section 14.1); the cash turnover method's "
        "allowance (section 14.2) is not modelled. The customer's duty to "
        "repay input tax on a supply it has not paid for within 6 months "
        "(regs 172G and 172H) is not modelled: supply firm_input_vat net of it. With "
        "both inputs at their default of 0 it is 0."
    )
    entity = Firm
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1994/23/section/36",
        "https://www.gov.uk/guidance/relief-from-vat-on-bad-debts-notice-70018",
        "https://www.gov.uk/guidance/flat-rate-scheme-for-small-businesses-vat-notice-733--2",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.vat
        standard = max_(firm("firm_vat_bad_debts_standard_rated", period), 0)
        reduced = max_(firm("firm_vat_bad_debts_reduced_rated", period), 0)
        return standard * p.standard_rate / (1 + p.standard_rate) + reduced * (
            p.reduced_rate / (1 + p.reduced_rate)
        )
