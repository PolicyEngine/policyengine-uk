from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_stamp_tax_on_shares_higher_rate(Variable):
    value_type = float
    entity = Firm
    label = "Stamp taxes on shares at 1.5% paid by the firm"
    documentation = (
        "Stamp duty reserve tax and stamp duty at 1.5% "
        "(gov.hmrc.stamp_taxes_on_shares.higher_rate) on UK securities transferred to "
        "a depositary receipt issuer or a clearance service that has not elected under "
        "Finance Act 1986 s.97A (firm_higher_rate_share_transfers), where the firm is "
        "the liable person: the issuer or operator, or the transferee where that "
        "issuer or operator is abroad with no UK branch or agency (ss.93(8), (9), "
        "96(6), (7)). Exemptions are left out of the input. Stamp duty on the "
        "instrument is credited against the reserve tax at the same rate (ss.93(7), "
        "96(5)), so the input is charged once. It is a separate charge on a different "
        "person from the 0.5% on purchases (firm_stamp_tax_on_shares), and receipts "
        "statistics do not split it out. Modelled from 2024-25, the first whole year "
        "with the exemptions in statute (Finance Act 2024 Sch 11 para 25); earlier "
        "years give 0. Not modelled: the Securities Transfer Tax (draft clauses, not "
        "yet law), announced to replace both taxes from late 2027 with a 1.5% higher "
        "charge for which the transferee would be liable."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1986/41/section/67",
        "https://www.legislation.gov.uk/ukpga/1986/41/section/70",
        "https://www.legislation.gov.uk/ukpga/1986/41/section/93",
        "https://www.legislation.gov.uk/ukpga/1986/41/section/96",
        "https://www.legislation.gov.uk/ukpga/2024/3/schedule/11/paragraph/25",
    )

    def formula_2024(firm, period, parameters):
        rate = parameters(period).gov.hmrc.stamp_taxes_on_shares.higher_rate
        return rate * max_(firm("firm_higher_rate_share_transfers", period), 0)
