from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ring_fence_corporation_tax(Variable):
    value_type = float
    entity = Firm
    label = "Firm corporation tax on ring fence profits"
    documentation = (
        "Corporation tax on ring fence profits: 19% where augmented profits do "
        "not exceed the ring fence lower limit, otherwise 30% less marginal "
        "relief up to the upper limit. Augmented profits include the company's "
        "other profits and exempt distributions, and the relief is for the ring "
        "fence share of them (section 279D); from April 2023 other profits get "
        "relief on their share in firm_marginal_relief. "
        "The limits are divided by one plus the number of associated companies; "
        "before April 2023 the law counts related 51% group companies, for which "
        "the model uses the same input. A company with "
        "firm_small_profits_rate_excluded pays 30%. Part of "
        "corporation_tax_before_credits."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/279A",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/279B",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/279D",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/279E",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.corporation_tax.ring_fence
        profits = firm("firm_ring_fence_chargeable_profits", period)
        augmented = firm("firm_augmented_profits", period)
        companies = 1 + firm("firm_n_associated_companies", period)
        lower = p.marginal_relief.lower_limit / companies
        upper = p.marginal_relief.upper_limit / companies
        share = np.divide(
            profits,
            augmented,
            out=np.zeros_like(augmented),
            where=augmented > 0,
        )
        relief = p.marginal_relief.fraction * max_(upper - augmented, 0) * share
        main_rate_tax = p.main_rate * profits
        return select(
            [
                firm("firm_small_profits_rate_excluded", period),
                augmented <= lower,
            ],
            [main_rate_tax, p.small_profits_rate * profits],
            default=main_rate_tax - relief,
        )
