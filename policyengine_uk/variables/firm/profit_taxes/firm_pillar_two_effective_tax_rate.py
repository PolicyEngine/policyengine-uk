from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_pillar_two_effective_tax_rate(Variable):
    value_type = float
    entity = Firm
    label = "Firm Pillar Two UK effective tax rate"
    documentation = (
        "The effective tax rate of the group's standard members in the UK "
        "for the domestic top-up tax: their covered taxes divided by their "
        "net adjusted profits (Finance (No. 2) Act 2023 s.132, applied by "
        "s.272(1)). Used only where supplied; otherwise it reports the "
        "Pillar Two minimum rate, so that no top-up arises, under the "
        "baseline or a reform to that rate. Leave the rate missing for a "
        "firm whose rate is unknown (NaN in a dataset, None in a situation): "
        "that firm takes the minimum rate, under the baseline or a reform. A "
        "firm that leaves the rate out of a situation in which another firm "
        "supplies one takes 0%, the full top-up. Never fill with 0, nor with "
        "0.15, which gives a top-up under a reform that raises the minimum "
        "rate. The model does not recompute a supplied rate. Corporation tax "
        "is a covered tax (s.132(1)), so a reform that cuts it lowers the rate "
        "in law and leaves the supplied rate unchanged in the model. Where the "
        "cut would take the rate below the minimum rate, the model shows no "
        "top-up and overstates the cut's cost. To count the top-up, supply the "
        "post-reform rate in the reform simulation. "
        "Where net profits are nil or less, s.132 Step 3 treats the rate as "
        "15%; the model does not apply that, as the rate is supplied. Where "
        "there is a net profit but covered taxes are negative, the rate is 0% "
        "and the negative amount reduces the covered taxes of the next period "
        "with a profit (s.202): firm_domestic_top_up_tax reads a negative rate "
        "as 0%, but nothing is carried forward, so the later period's rate "
        "must be supplied after that reduction."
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
