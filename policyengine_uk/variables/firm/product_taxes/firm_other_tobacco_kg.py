from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_other_tobacco_kg(Variable):
    label = (
        "Other smoking and chewing tobacco the firm releases for consumption, "
        "in kilograms"
    )
    documentation = (
        "Kilograms of other smoking tobacco and chewing tobacco the firm "
        "itself releases for consumption in the UK in the year, as the manufacturer, warehousekeeper or "
        "importer liable for tobacco products duty at the per-kilogram rate "
        "in row 4 of the Tobacco Products Duty Act 1979 Schedule 1 "
        "table. Wholesalers and retailers supply 0. Defaults to 0."
    )
    entity = Firm
    definition_period = YEAR
    hidden_input = True
    value_type = float
    unit = "kilogram"
    reference = "https://www.legislation.gov.uk/ukpga/1979/7/schedule/1"
