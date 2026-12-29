from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ring_fence_cluster_area_relevant_income(Variable):
    value_type = float
    entity = Firm
    label = "Firm ring fence cluster area relevant income"
    documentation = (
        "The company's production income from oil extraction in its cluster "
        "areas, taken into account in its adjusted ring fence profits, with "
        "tariff receipts attributed on a just and reasonable basis. It limits "
        "how much cluster area allowance is activated in the year, so at the "
        "default of 0 none is. Each cluster area has its own limit in law; "
        "the model pools them."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = ("https://www.legislation.gov.uk/ukpga/2010/4/section/356JH",)
