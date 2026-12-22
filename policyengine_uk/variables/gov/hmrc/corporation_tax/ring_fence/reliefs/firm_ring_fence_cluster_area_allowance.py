from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ring_fence_cluster_area_allowance(Variable):
    value_type = float
    entity = Firm
    label = "Firm ring fence activated cluster area allowance"
    documentation = (
        "Cluster area allowance activated in the year: 62.5% of the year's "
        "relievable investment expenditure in cluster areas plus the "
        "unactivated balance brought forward, up to the relevant income of "
        "the cluster areas. It reduces adjusted ring fence profits, not below "
        "nil, and so the supplementary charge; any part above them is carried "
        "forward, which is not modelled. Not modelled either: limits area by "
        "area, reference periods for changes in equity share and transfers on "
        "disposal."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/356JF",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/356JG",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/356JH",
    )

    def formula(firm, period, parameters):
        rate = parameters(
            period
        ).gov.hmrc.corporation_tax.ring_fence.reliefs.cluster_area_allowance_rate

        def supplied(name):
            return max_(firm(f"firm_ring_fence_cluster_area_{name}", period), 0)

        unactivated = rate * supplied("expenditure") + supplied(
            "unactivated_allowance_brought_forward"
        )
        return min_(unactivated, supplied("relevant_income"))
