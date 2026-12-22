from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_devolved_debt_advice_levy(Variable):
    value_type = float
    entity = Firm
    label = "Devolved authorities debt advice levy"
    documentation = (
        "Devolved authorities (DA) debt advice levy, collected by the FCA "
        "under FEES 7B to recover the Treasury's costs of debt advice in "
        "Scotland, Wales and Northern Ireland (FSMA s.137SB), for the fee "
        "year starting 1 April of the model year. Firms across the UK pay "
        "it. A rate per £ million of secured residential lending (A.2) and "
        "per £ million of consumer credit lending (CC.3), from FEES 7B "
        "Annex 1R Part 4. Coded as the Handbook tariff, not as a share of a "
        "published total. Bases are used as exact amounts. Rates read for 2026/27; earlier years give 0 and later years carry the 2026/27 rates forward (carried forward, not a forecast). "
        "Not modelled: the exemption of "
        "credit unions and community finance organisations on their first "
        "£2 million of lending."
    )
    definition_period = YEAR
    unit = GBP
    reference = ("https://handbook.fca.org.uk/handbook/fees7b/fees7bs3",)

    def formula(firm, period, parameters):
        p = parameters(period).gov.fca.devolved_debt_advice_levy
        secured = max_(firm("firm_fees_secured_residential_lending", period), 0) / 1e6
        lending = max_(firm("firm_fees_consumer_credit_lending", period), 0) / 1e6
        return where(p.in_force, p.a2.calc(secured) + p.cc3.calc(lending), 0)
