from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class electricity_generator_levy(Variable):
    value_type = float
    entity = Firm
    label = "Electricity generator levy"
    documentation = (
        "Electricity generator levy (Finance (No. 2) Act 2023 Part 5): the "
        "rate times the generating undertaking's exceptional generation "
        "receipts, which are its supplied receipts after the benchmark "
        "amount and allowable costs (firm_egl_receipts_before_allowance) "
        "less its share of the £10 million revenue allowance (s.279). The "
        "rate is 45% from 1 January 2023 and 55% from 1 July 2026, to 31 "
        "March 2028 (s.280(2)), day-weighted over each financial year from "
        "1 April to 31 March, as the time basis split of a straddling "
        "period requires (Taxation (Energy and Vehicles) Act 2026 s.1(3)-"
        "(4)): 2026-27 is (91 x 45% + 274 x 55%) / 365 = 52.51%. The "
        "announced extension beyond March 2028 is not law and not modelled. "
        "Not modelled: the derivation of the receipts (the benchmark price, "
        "generation volumes, allowable costs and the 50,000 MWh threshold, "
        "all in the input). For 2022-23 the law charges the actual receipts "
        "of 1 January to 31 March 2023, with the allowance cut to 90/365 "
        "(s.279(6)(b)); the model takes 90/365 of the year's receipts and "
        "allowance instead, assuming receipts accrue evenly."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2023/30/section/279",
        "https://www.legislation.gov.uk/ukpga/2023/30/section/280",
        "https://www.legislation.gov.uk/ukpga/2026/26/section/1",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.electricity_generator_levy
        receipts = firm("firm_egl_receipts_before_allowance", period)
        share = clip(firm("firm_egl_allowance_share", period), 0, 1)
        return p.rate * max_(receipts - p.allowance * share, 0)
