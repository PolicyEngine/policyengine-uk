from policyengine_uk.model_api import *


class firm_brs_bid_property_owner_levy_paid(Variable):
    value_type = float
    entity = Firm
    label = "Property owner business improvement district levy (England)"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the levy the "
        "firm pays as owner of a relevant property interest in a property "
        "owner business improvement district (BRS-BID), at the rate set in "
        "the BID proposal approved by ballot. Such BIDs exist only where a "
        "business rate supplement is in force (in practice London's "
        "Crossrail BRS). A term of firm_statutory_levies through the fee "
        "table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2014/3204/made"
