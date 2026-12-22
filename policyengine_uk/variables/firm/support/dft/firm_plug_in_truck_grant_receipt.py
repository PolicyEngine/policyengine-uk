from policyengine_uk.model_api import *


class firm_plug_in_truck_grant_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Plug-in truck grant received by the firm"
    documentation = (
        "An amount supplied, not a computed rule: the plug-in truck grant "
        "for new zero-emission trucks that the firm received in the year. "
        "The Office for Zero Emission Vehicles (DfT) pays it from Exchequer "
        "funds through the dealer or maker, who takes it off the price. The "
        "rates are on GOV.UK: 20% of the price for 4.25 to 12 tonnes and "
        "40% over 12 tonnes (30% for a large enterprise in Northern "
        "Ireland), capped at £15,000, £37,000, £52,000 or £81,000 a truck by "
        "weight band, for up to 100 trucks a customer a year. It is not "
        "computed because each truck's price matters around the cap, which "
        "would need a count and a price for every band, and a temporary "
        "uplift from January 2026 is published only in a press release. "
        "Grant-funded spending may also reduce the capital allowances the "
        "firm can claim; that is not modelled. Defaults to 0. It is not "
        "netted off any tax."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.gov.uk/plug-in-vehicle-grants/trucks",
        "https://www.gov.uk/government/publications/plug-in-vehicle-grant-portal-guidance/using-the-plug-in-vehicle-grant-portal",
    )
