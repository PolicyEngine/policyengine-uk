from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class unassessed_transfer_pricing_profits_charge(Variable):
    value_type = float
    entity = Firm
    label = "Corporation tax on unassessed transfer pricing profits"
    documentation = (
        "Corporation tax on the unassessed transfer pricing profits HMRC "
        "assesses (firm_diverted_profits), for accounting periods beginning "
        "on or after 1 January 2026, when it replaces diverted profits tax "
        "(Finance Act 2026 s.46 and Sch. 5). The rate is the underlying "
        "corporation tax rate plus 6 points (Taxation (International and "
        "Other Provisions) Act 2010 s.217A(3)), taken as the main rate, so "
        "31% while the main rate is 25%, and a main rate reform moves it. "
        "The model's periods begin on 1 April, so 2026-27 is the first year. "
        "It is corporation tax in law (s.217A(1) and (2)), but it is kept out "
        "of corporation_tax so that credits there cannot absorb it, and no "
        "relief may be set against it (s.217R). No receipts series is kept "
        "for it. Not "
        "modelled: the company's own underlying rate where it differs from "
        "the main rate (marginal relief, ring fence profits with the "
        "supplementary charge, or a bank's surcharge, s.217A(4)), and how "
        "the profits are found (ss.217B to 217E, in the input)."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2026/11/section/46",
        "https://www.legislation.gov.uk/ukpga/2026/11/schedule/5/enacted",
    )

    def formula(firm, period, parameters):
        hmrc = parameters(period).gov.hmrc
        ct = hmrc.corporation_tax
        rate = ct.main_rate + ct.unassessed_transfer_pricing_profits.rate_uplift
        profits = max_(firm("firm_diverted_profits", period), 0)
        return where(hmrc.diverted_profits_tax.in_force, 0, rate * profits)
