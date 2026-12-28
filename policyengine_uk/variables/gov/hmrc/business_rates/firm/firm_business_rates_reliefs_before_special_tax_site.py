from policyengine_uk.model_api import *
from policyengine_uk.utils.firm_business_rates import RESIDUAL_RELIEFS


class firm_business_rates_reliefs_before_special_tax_site(Variable):
    value_type = float
    entity = Firm
    label = "Business rates reliefs of the firm before special tax site relief"
    documentation = (
        "Business rates reliefs and exemptions of the firm other than "
        "freeport and investment zone relief, film studios relief, "
        "electric vehicle charging point relief and local discretionary "
        "relief: "
        "firm_business_rates_main_reliefs, and then, each on what is left "
        "of the bill after those before it, improvement relief, partly "
        "occupied property relief, the small business rate relief grace "
        "period, Fresh Start and new-build relief in Scotland, heat network, "
        "public lavatories and rural relief, day nursery and district "
        "heating relief in Scotland, and Back in Business and hardship "
        "relief in Northern Ireland (RESIDUAL_RELIEFS in "
        "policyengine_uk/utils/firm_business_rates.py)."
    )
    definition_period = YEAR
    unit = GBP
    adds = ["firm_business_rates_main_reliefs", *RESIDUAL_RELIEFS]
