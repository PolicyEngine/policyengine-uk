from policyengine_uk.model_api import *


class firm_sepa_charges_other_paid(Variable):
    value_type = float
    entity = Firm
    label = "SEPA charges not computed by a row"
    documentation = (
        "An amount supplied by the firm, not a computed rule: Scottish "
        "Environment Protection Agency charges other than the rows of "
        "gov.fees.sepa: authorisation charges under the Environmental "
        "Regulation (Scotland) Charging Scheme 2025 (about 360 activities, "
        "each with an application charge and an activity component, plus an "
        "environmental component of SEPA's environmental score times a "
        "financial factor: £467.12 air, £1,763.96 public sewage discharges, "
        "£379.34 other discharges to water, £6,516.62 waste, £22.99 "
        "abstraction, £2.09 impounding, which the model cannot derive), UK "
        "ETS charges other than the four subsistence rows (aircraft "
        "operators, applications, variations, transfers, surrenders, "
        "revocation, the hourly rate, and installations in a second "
        "emissions band), waste shipment charges other than the four "
        "from-Scotland rows (shipments to Scotland, ship or offshore "
        "notifications, amendments, pre-consent, guarantees, data input, "
        "and notifications in a second band), PCB registration charges, and "
        "varying, transferring or giving up a waste carrier, broker or "
        "dealer registration. "
        "It excludes the SEPA rows coded in the table and the SEPA share of "
        "packaging fees. A term of firm_statutory_fees through the fee "
        "table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.sepa.org.uk/regulation/charging-information/sepa-charging-schemes/"
    )


class firm_sepa_ets_permit_estimated_emissions(Variable):
    value_type = float
    entity = Firm
    label = (
        "Estimated annual emissions in the firm's Scottish UK ETS installation permit"
    )
    documentation = (
        "The estimated annual emissions, in tonnes of CO2 equivalent, "
        "stated in the firm's UK ETS installation permit administered by "
        "SEPA, which picks the band of the yearly subsistence charge (GHG "
        "ETS (Scotland) Charging Scheme 2025 paras 5.1 and 5.2). An input, "
        "not a charge: the tier measure of "
        "gov.fees.sepa.ets_installation_subsistence and "
        "ets_installation_subsistence_free_allocation. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "tonne CO2e"
    reference = "https://www.sepa.org.uk/media/aawjzp3n/greenhouse-gas-emissions-trading-scotland-charging-scheme-2025-as-amended.pdf"


class firm_sepa_waste_shipments_per_notification(Variable):
    value_type = float
    entity = Firm
    label = "Shipments in each of the firm's SEPA waste shipment notifications"
    documentation = (
        "The number of shipments in the firm's waste shipment notifications "
        "from Scotland, which picks the band of the notification charge "
        "(Transfrontier Shipment of Waste Fees and Charges (Scotland) "
        "Scheme 2024 Table 1). An input, not a charge: the tier measure of "
        "the four gov.fees.sepa.waste_shipment rows. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "shipment"
    reference = "https://www.sepa.org.uk/media/shajdkjx/the-transfrontier-shipment-legal-scheme.docx"
