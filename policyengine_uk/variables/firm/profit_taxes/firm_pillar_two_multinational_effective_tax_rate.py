from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_pillar_two_multinational_effective_tax_rate(Variable):
    value_type = float
    entity = Firm
    label = "Firm Pillar Two effective tax rate for the multinational top-up tax"
    documentation = (
        "The effective tax rate of the low-taxed territories whose top-up "
        "amounts the multinational top-up tax charges on this firm: each "
        "territory's covered taxes divided by its net adjusted profits (Finance "
        "(No. 2) Act 2023 s.132). With several territories, supply their "
        "average weighted by what each adds to "
        "firm_pillar_two_multinational_excess_profit, and average only "
        "territories below 15%: one above it would hide the top-up of the "
        "others. Never supply a negative rate, nor put one into the average: "
        "where a territory has a profit and its covered taxes are negative, "
        "s.202 sets the rate at 0% and carries the negative balance to the next "
        "period with a profit. The model carries nothing forward, so supply "
        "that later period's rate after the reduction. Used only where "
        "supplied; otherwise it reports the Pillar Two minimum rate, so that no "
        "top-up arises, under the baseline or a reform to that rate. Leave the "
        "rate missing for a firm whose rate is unknown (NaN in a dataset, None "
        "in a situation): that firm takes the minimum rate, under the baseline "
        "or a reform. A firm that leaves the rate out of a situation in which "
        "another firm supplies one takes 0%, the full top-up. Never fill with "
        "0, nor with 0.15, which gives a top-up under a reform that raises the "
        "minimum rate."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "/1"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2023/30/section/132",
        "https://www.legislation.gov.uk/ukpga/2023/30/section/202",
    )

    def formula(firm, period, parameters):
        minimum_rate = parameters(period).gov.hmrc.pillar_two.minimum_rate
        return np.full(firm.count, minimum_rate)
