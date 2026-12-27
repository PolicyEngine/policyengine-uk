from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_poultry_biosecurity_review_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Poultry biosecurity review payments received by the firm"
    documentation = (
        "Poultry Biosecurity Review payments, which Defra pays from Exchequer "
        "funds towards a vet's biosecurity review of a poultry site in "
        "England. Formula: reviews (firm_poultry_biosecurity_reviews, floored "
        "at 0) times gov.defra.poultry_biosecurity_review.payment_per_review. "
        "The scheme opened in 2026-27 and reviews must be done by 31 "
        "December 2028, so the rule gives 0 before 2026 and from 2029. Not "
        "modelled: the bird minimums (1,000 chickens, or 500 ducks, geese "
        "or turkeys of one species, per site) and the limit of 3 reviews "
        "per site at least 10 months apart. The payments are taxable trading "
        "receipts; they are not netted off any tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.gov.uk/guidance/poultry-biosecurity-review-funding-guidance-for-poultry-keepers-and-vets"

    def formula(firm, period, parameters):
        p = parameters(period).gov.defra.poultry_biosecurity_review
        reviews = max_(firm("firm_poultry_biosecurity_reviews", period), 0)
        return reviews * p.payment_per_review
