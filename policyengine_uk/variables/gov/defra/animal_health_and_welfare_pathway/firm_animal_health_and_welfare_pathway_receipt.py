from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *

REVIEW_SPECIES = ("pigs", "sheep", "beef", "dairy")
FOLLOW_UP_TYPES = (
    "pigs",
    "sheep",
    "beef_with_pi_hunt",
    "beef_without_pi_hunt",
    "dairy_with_pi_hunt",
    "dairy_without_pi_hunt",
)


class firm_animal_health_and_welfare_pathway_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Animal Health and Welfare Pathway vet visit payments received by the firm"
    documentation = (
        "Animal Health and Welfare Pathway payments, which Defra pays from "
        "Exchequer funds towards a vet's annual health and welfare review "
        "and endemic disease follow-up for cattle, pigs and sheep in "
        "England. Formula: for each species, review visits "
        "(firm_ahwp_review_visits_<species>) times "
        "gov.defra.animal_health_and_welfare_pathway.review_payment, plus "
        "follow-up visits (firm_ahwp_follow_up_visits_<type>) times "
        "follow_up_payment, with beef and dairy follow-ups split by whether "
        "they include a PI hunt. Payments are per visit, not per animal. "
        "Model year 2025 reads the rates for visits from 26 June 2025, and "
        "2026 and 2027 the rates for visits from 22 January 2026. Defra's "
        "guidance limits each species to 4 reviews by 19 June 2027, but no "
        "page read ends review or follow-up payments, so their rates carry "
        "forward, not a forecast. There are no published rates before 2025, so the rule "
        "gives 0 there (not modelled). Not modelled: the herd size minimums (11 cattle, "
        "51 pigs, 21 sheep), the limit of 4 reviews per species per "
        "agreement, and visits in one fiscal year paid at different rates. "
        "The payments are taxable trading receipts; they are not netted off "
        "any tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.gov.uk/guidance/how-much-you-can-claim-to-improve-animal-health-and-welfare",
        "https://www.gov.uk/guidance/plan-an-animal-health-and-welfare-review",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.defra.animal_health_and_welfare_pathway
        total = np.zeros(firm.count)
        for species in REVIEW_SPECIES:
            visits = max_(firm(f"firm_ahwp_review_visits_{species}", period), 0)
            total = total + visits * p.review_payment[species]
        for kind in FOLLOW_UP_TYPES:
            visits = max_(firm(f"firm_ahwp_follow_up_visits_{kind}", period), 0)
            total = total + visits * p.follow_up_payment[kind]
        return total
