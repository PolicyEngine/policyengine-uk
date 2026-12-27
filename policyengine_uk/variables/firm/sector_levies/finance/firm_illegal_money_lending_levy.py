from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_illegal_money_lending_levy(Variable):
    value_type = float
    entity = Firm
    label = "Illegal money lending levy"
    documentation = (
        "Illegal money lending (IML) levy, collected by the FCA for HM "
        "Treasury under FEES 13, for the fee year starting 1 April of the "
        "model year: a flat rate for a firm with limited consumer credit "
        "permission (fee block CC1), and for a fully authorised consumer "
        "credit firm (CC2) a flat amount plus a rate per £1,000 of consumer "
        "credit income over £250,000 (FEES 13 Annex 1R). Rates read for 2026/27; earlier years give 0 and later years carry the 2026/27 rates forward (carried forward, not a forecast)."
    )
    definition_period = YEAR
    unit = GBP
    reference = ("https://handbook.fca.org.uk/handbook/fees13/fees13s3",)

    def formula(firm, period, parameters):
        p = parameters(period).gov.fca.illegal_money_lending_levy
        income = max_(firm("firm_fees_consumer_credit_income", period), 0) / 1e3
        cc1 = where(firm("firm_fca_fee_block_cc1", period), p.cc1_flat, 0)
        cc2 = where(
            firm("firm_fca_fee_block_cc2", period), p.cc2_flat + p.cc2.calc(income), 0
        )
        return where(p.in_force, cc1 + cc2, 0)
