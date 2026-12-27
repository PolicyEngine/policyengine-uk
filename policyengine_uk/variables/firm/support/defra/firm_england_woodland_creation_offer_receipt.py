from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_england_woodland_creation_offer_receipt(Variable):
    value_type = float
    entity = Firm
    label = "England Woodland Creation Offer payments received by the firm"
    documentation = (
        "England Woodland Creation Offer (EWCO) payments: capital for "
        "standard cost items, additional contributions per hectare and "
        "annual maintenance, which the Forestry Commission pays from "
        "Exchequer funds in England. This is an amount supplied, not a "
        "computed rule: it needs units of 38 standard cost items, hectares "
        "for each additional contribution and actual-cost infrastructure, "
        "more than six inputs, so the firm supplies the total received in "
        "the year. Grant-funded spending may also reduce the capital "
        "allowances the firm can claim (expenditure met by a public grant); "
        "that is not modelled. The receipt is not netted off any tax. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/guidance/england-woodland-creation-offer"
