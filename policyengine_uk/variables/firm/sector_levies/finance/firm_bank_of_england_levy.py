from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_bank_of_england_levy(Variable):
    value_type = float
    entity = Firm
    label = "Bank of England levy"
    documentation = (
        "Bank of England levy (Bank of England Act 1998 Sch 2ZA; SI 2024/252 "
        "reg 3), paid by banks and building societies whose average "
        "liability base for the reference period is above £600 million. "
        "The levy is AL x EL / TEL: the anticipated levy requirement for the "
        "levy year, times the firm's average liability base above £600 "
        "million, divided by the total of all levy payers' bases above £600 "
        "million. AL and TEL are the totals the Bank publishes for each levy "
        "year (1 March to the end of February); model year Y is the levy "
        "year starting 1 March Y. The rate AL / TEL is derived, not set by "
        "law (about 0.0205% for 2026/27). Coded for 2025/26 and 2026/27; "
        "2024/25 (no published TEL) gives 0, and 2027/28 (not yet "
        "published) carries the 2026/27 figures forward (carried forward, "
        "not a forecast). "
        "Not modelled: the Bank's adjustments for new levy payers (reg "
        "3(4)) and its choice of reference period or method where data are "
        "missing (reg 3(6) and (7))."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2024/252/regulation/3",
        "https://www.bankofengland.co.uk/about/governance-and-funding/levy",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.boe.levy
        base = max_(firm("firm_boe_levy_liability_base", period), 0)
        excess = where(base > p.threshold, base - p.threshold, 0)
        # Derived rate: the published total over the published sector base.
        rate = p.anticipated_levy_requirement / p.total_eligible_liabilities
        return where(p.in_force, excess * rate, 0)
