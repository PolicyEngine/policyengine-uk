from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *
from policyengine_uk.utils.firm_loss_reliefs import (
    donations_relief,
    reliefs_against_total_profits,
)


class firm_patent_box_applicable_rate(Variable):
    value_type = float
    entity = Firm
    label = "Firm Patent Box applicable rate"
    documentation = (
        "The rate in the Patent Box formula: the main rate before 1 April "
        "2023 (MR), and from then the small profits rate where the company "
        "is charged at it and the main rate otherwise (AR, F(No.2)A 2023 "
        "s.11). The small profits test reads augmented profits: taxable "
        "total profits, after charitable donations, Part 5 group relief, "
        "carried-forward losses "
        "and Part 5A group relief (CTA 2010 s.4(2), s.18A and s.18L), plus "
        "tonnage tax profits, exempt distributions and ring fence profits. "
        "They count the corporate interest restriction's adjustment "
        "(firm_cir_profit_adjustment), which is added before the reliefs. "
        "The model follows HMRC's manual (CIRD201020) "
        "and takes those profits before the Patent Box deduction, with the "
        "reliefs worked out again against them (a model construction: where "
        "the 50% loss restriction binds, this can differ from adding the "
        "deduction back to the actual taxable profits). The other reading is the statute's: the "
        "words of s.357A(3) test the rate charged on taxable total profits, "
        "which are after the deduction. The two differ where the deduction "
        "itself takes the company to or under the lower limit: 2025, profits "
        "55,000, relevant IP profits 30,000 gives corporation tax of £7,030 "
        "here and would give £7,750 on the statute's words."
    )
    definition_period = YEAR
    unit = "/1"
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/357A",
        "https://www.legislation.gov.uk/ukpga/2023/30/section/11",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/4",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/18A",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/18L",
        "https://www.legislation.gov.uk/ukpga/2000/17/schedule/22/paragraph/3",
        "https://www.gov.uk/hmrc-internal-manuals/corporate-intangibles-research-and-development-manual/cird201020",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.corporation_tax
        if not p.small_profits_rate_applies:
            return np.full(firm.count, p.main_rate)
        # The interest adjustment and the tonnage tax profits depend only on
        # supplied inputs, not on the Patent Box deduction, so no cycle forms.
        profits = firm("firm_profits_before_patent_box", period) + firm(
            "firm_cir_profit_adjustment", period
        )
        group_relief, losses_used, part_5a = reliefs_against_total_profits(
            firm, period, parameters, profits
        )
        donations = donations_relief(firm, period, profits)
        taxable = max_(profits - donations - group_relief - losses_used - part_5a, 0)
        augmented = (
            taxable
            + firm("firm_tonnage_tax_profits", period)
            + firm("firm_exempt_distributions", period)
            + firm("firm_ring_fence_chargeable_profits", period)
        )
        small = (augmented <= firm("firm_corporation_tax_lower_limit", period)) & ~firm(
            "firm_small_profits_rate_excluded", period
        )
        return where(small, p.small_profits_rate, p.main_rate)
