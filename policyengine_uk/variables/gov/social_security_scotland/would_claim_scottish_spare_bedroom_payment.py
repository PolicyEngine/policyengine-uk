from policyengine_uk.model_api import *


class would_claim_scottish_spare_bedroom_payment(Variable):
    value_type = bool
    entity = BenUnit
    label = (
        "Would claim a Discretionary Housing Payment for a spare bedroom in Scotland"
    )
    documentation = (
        "Whether the family applies for the Discretionary Housing Payment that "
        "makes up the spare bedroom reduction. A council pays only on a claim. "
        "True by default: the Scottish Government funds the payment for every "
        "tenant affected and has asked them all to apply. The model has no "
        "take-up rate. Set it to false for a tenant who doesn't get it."
    )
    definition_period = YEAR
    default_value = True
    reference = (
        "https://www.legislation.gov.uk/uksi/2001/1167/regulation/3",
        "https://www.legislation.gov.uk/asp/2018/9/section/90",
        "https://www.parliament.scot/chamber-and-committees/official-report/search-what-was-said-in-parliament/chamber-and-committees/official-report/what-was-said-in-parliament/meeting-of-parliament-07-05-2014?meeting=9153&iob=88850",
    )
