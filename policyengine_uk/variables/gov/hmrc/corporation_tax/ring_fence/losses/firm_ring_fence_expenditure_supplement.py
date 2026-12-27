from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ring_fence_expenditure_supplement(Variable):
    value_type = float
    entity = Firm
    label = "Firm ring fence expenditure supplement for the year"
    documentation = (
        "Post-commencement ring fence expenditure supplement on a claim for "
        "the year: 10% of the ring fence pool after adding this year's ring "
        "fence loss and taking off the relief given in the year and "
        "firm_ring_fence_supplement_pool_reductions, for at most 10 periods "
        "of claim. The year's loss enters the pool less the part used "
        "against other profits and the part surrendered for an R&D payable "
        "credit. The supplement is a loss that relieves ring fence profits "
        "of later periods only (section 321(2A)), so it changes no tax of "
        "this year. The model does not carry it forward: add it to next "
        "year's firm_ring_fence_losses_brought_forward and "
        "firm_ring_fence_supplement_pool_brought_forward. It does not "
        "reduce energy profits levy profits. Not modelled: supplement for "
        "periods before the trade began, claims for part of the supplement "
        "and accounting periods under 12 months."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/310",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/311",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/321",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/322",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/326",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/327",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/329",
        "https://www.legislation.gov.uk/ukpga/2022/40/section/1",
    )

    def formula(firm, period, parameters):
        p = parameters(
            period
        ).gov.hmrc.corporation_tax.ring_fence.expenditure_supplement
        earlier_periods = firm("firm_ring_fence_supplement_periods_claimed", period)
        claims = firm("firm_claims_ring_fence_expenditure_supplement", period) & (
            earlier_periods < p.period_limit
        )
        # The year's loss that is carried forward (s.323(1)). A loss
        # surrendered for an R&D payable credit is not (CTA 2009 s.1062).
        loss_carried_forward = max_(
            -firm("firm_ring_fence_profits_after_rd_relief", period)
            - firm("firm_ring_fence_loss_used_against_other_profits", period)
            - where(
                firm("firm_rd_relief_in_ring_fence", period),
                firm("firm_rd_surrenderable_loss", period),
                0,
            ),
            0,
        )
        # Losses are added before the reductions (s.326(4)).
        relief_given = firm("firm_ring_fence_losses_used", period) + firm(
            "firm_ring_fence_losses_brought_forward_used_against_other_profits",
            period,
        )
        reference_amount = max_(
            max_(firm("firm_ring_fence_supplement_pool_brought_forward", period), 0)
            + loss_carried_forward
            - relief_given
            - max_(firm("firm_ring_fence_supplement_pool_reductions", period), 0),
            0,
        )
        return where(claims, p.rate * reference_amount, 0)
