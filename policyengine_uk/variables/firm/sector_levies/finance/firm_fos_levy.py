from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_fos_levy(Variable):
    value_type = float
    entity = Firm
    label = "Financial Ombudsman Service general levy"
    documentation = (
        "General levy for the Financial Ombudsman Service's compulsory "
        "jurisdiction, collected by the FCA under FEES 5 Annex 1R, for the "
        "fee year starting 1 April of the model year. It is coded as the "
        "Handbook tariff, not as a share of the £86 million expected total "
        "(the sector tariff bases are not published on an HTML page): "
        "industry block 1 per relevant account, blocks 2 and 4 per £1,000 "
        "of gross written premium, each subject to its minimum levy, block "
        "19's flat levy for limited-permission consumer credit firms, and "
        "block 20's flat levy plus a rate on consumer credit income above "
        "£250,000. A firm is taken to be in blocks 1, 2 and 4 when it has a "
        "positive tariff base there. Rates read for 2026/27; earlier years give 0 and later years carry the 2026/27 rates forward (carried forward, not a forecast). "
        "Not modelled, supply them in firm_fos_levy_other_blocks: "
        "the other industry blocks, the use of relevant-business premium "
        "(RGWP), the nil levy of not-for-profit debt advice bodies, and case "
        "fees."
    )
    definition_period = YEAR
    unit = GBP
    reference = ("https://handbook.fca.org.uk/handbook/fees5/fees5s10",)

    def formula(firm, period, parameters):
        p = parameters(period).gov.fos.levy

        def base(variable):
            return max_(firm(variable, period), 0)

        accounts = base("firm_fos_relevant_accounts")
        general = base("firm_fees_general_insurance_premiums") / 1e3
        life = base("firm_fees_life_insurance_premiums") / 1e3
        block_1 = where(
            accounts > 0, max_(accounts * p.block_1_rate, p.block_1_minimum), 0
        )
        block_2 = where(
            general > 0, max_(general * p.block_2_rate, p.block_2_minimum), 0
        )
        block_4 = where(life > 0, max_(life * p.block_4_rate, p.block_4_minimum), 0)
        block_19 = where(firm("firm_fca_fee_block_cc1", period), p.block_19_flat, 0)
        credit_income = base("firm_fees_consumer_credit_income") / 1e3
        block_20 = where(
            firm("firm_fca_fee_block_cc2", period),
            p.block_20_flat + p.block_20.calc(credit_income),
            0,
        )
        computed = block_1 + block_2 + block_4 + block_19 + block_20
        other = base("firm_fos_levy_other_blocks")
        return where(p.in_force, computed, 0) + other
