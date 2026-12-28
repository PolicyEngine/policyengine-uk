from policyengine_uk.model_api import *


class firm_business_rates_reliefs(Variable):
    value_type = float
    entity = Firm
    label = "Business rates reliefs of the firm"
    documentation = (
        "Total business rates reliefs and exemptions of the firm: those in "
        "firm_business_rates_reliefs_before_special_tax_site, and then "
        "freeport and investment zone relief on what is left of the bill "
        "(firm_special_tax_site_rates_relief), then film studios relief "
        "(firm_film_studio_rates_relief), electric vehicle charging "
        "point relief (firm_ev_charging_point_rates_relief), and last the "
        "discretionary relief the council gave, as supplied "
        "(firm_local_discretionary_rates_relief)."
    )
    definition_period = YEAR
    unit = GBP
    adds = [
        "firm_business_rates_reliefs_before_special_tax_site",
        "firm_special_tax_site_rates_relief",
        "firm_film_studio_rates_relief",
        "firm_ev_charging_point_rates_relief",
        "firm_local_discretionary_rates_relief",
    ]
