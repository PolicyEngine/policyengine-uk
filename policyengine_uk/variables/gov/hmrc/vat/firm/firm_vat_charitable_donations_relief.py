from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_vat_charitable_donations_relief(Variable):
    label = "VAT relief on donations of goods to charity (memo)"
    documentation = (
        "A memo line, in no total. Output VAT, at the standard rate, that a "
        "registered firm no longer owes from 1 April 2026 on qualifying "
        "donations of goods to charity (firm_charitable_donations_of_goods; "
        "VATA 1994 Sch 4 paras 5(2)(c) and 5A, Finance Act 2026 s.83). The "
        "model does not charge VAT on the deemed supply of business gifts at "
        "all, so the relief is already netted in its supplies and must not "
        "reduce firm VAT again. 0 before 1 April 2026 and for a firm that is "
        "not registered. A year that straddles 1 April 2026 is read at 30 "
        "April, so 2026 counts the whole year."
    )
    entity = Firm
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1994/23/schedule/4/paragraph/5A",
        "https://www.legislation.gov.uk/ukpga/2026/11/section/83",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.vat
        if not p.charitable_donations.in_effect:
            return np.zeros(firm.count)
        donations = max_(firm("firm_charitable_donations_of_goods", period), 0)
        registered = firm("firm_vat_registered", period)
        return where(registered, donations * p.standard_rate, 0)
