from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_flood_re_levy(Variable):
    value_type = float
    entity = Firm
    label = "Flood Re Levy 1"
    documentation = (
        "Flood Re Levy 1: every insurer that writes UK home insurance pays "
        "Flood Re a share of a fixed total levy for each financial year from "
        "2016-17, due on 1 April (Water Act 2014 s66; SI 2015/1902 regs 8 "
        "and 9). The levy is TL x X / Y: TL is the total set in the "
        "regulations (£180m, £135m from 1 April 2022, £160m from 1 April "
        "2025; gov.flood_re.levy_1.total), X the insurer's home insurance "
        "gross written premium for the preceding calendar year and Y the sum "
        "of all insurers' X. Y is not published, so the firm supplies its "
        "share X / Y (firm_flood_re_levy_share); the total is the law's. "
        "Paid by insurers only; 0 when the share is unset. Not modelled: "
        "Levy 2 and other additional levy or contributions (regs 10 to 12), "
        "Flood Re's reinsurance premiums and excesses, Flood Re's estimate "
        "of X for an insurer that does not make a return (reg 8(3)), and "
        "later adjustments to instalments (reg 9(2))."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2015/1902/regulation/8",
        "https://www.legislation.gov.uk/uksi/2015/1902/regulation/9",
        "https://www.legislation.gov.uk/uksi/2025/373/made",
    )

    def formula(firm, period, parameters):
        total = parameters(period).gov.flood_re.levy_1.total
        share = clip(firm("firm_flood_re_levy_share", period), 0, 1)
        return total * share
