from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ni_beef_carbon_reduction_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Beef Carbon Reduction Scheme payments received by the firm"
    documentation = (
        "Northern Ireland's Beef Carbon Reduction Scheme. DAERA pays it from "
        "Exchequer funds (the devolved budget; it is funded by top-slicing "
        "Farm Sustainability Payment entitlement values, so the two are not "
        "double counted as payments, but their budgets should not be added). "
        "Formula: eligible animals (firm_ni_bcr_eligible_animals, floored at "
        "0) times gov.daera.agriculture.beef_carbon_reduction.rate (£75). "
        "The model year reads the scheme (calendar) year; DAERA pays each "
        "scheme year's animals the following spring. The scheme runs for the "
        "2024 to 2027 scheme years, so the rule gives 0 before 2024 and from "
        "2028. Not modelled: the Northern Ireland-wide limit of 352,000 "
        "animals a year, and the age and residency conditions, which the "
        "input already applies. The payment is a taxable trading receipt; it "
        "is not netted off any tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.daera-ni.gov.uk/articles/beef-carbon-reduction-scheme-qa",
        "https://www.daera-ni.gov.uk/articles/sap-payment-schemes",
    )

    def formula(firm, period, parameters):
        rate = parameters(period).gov.daera.agriculture.beef_carbon_reduction.rate
        animals = max_(firm("firm_ni_bcr_eligible_animals", period), 0)
        return animals * rate
