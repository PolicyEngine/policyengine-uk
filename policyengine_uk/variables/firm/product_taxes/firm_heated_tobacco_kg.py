from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_heated_tobacco_kg(Variable):
    label = "Tobacco for heating the firm releases for consumption, in kilograms"
    documentation = (
        "Kilograms of tobacco for heating the firm itself releases "
        "for consumption in the UK in the year, as the manufacturer, warehousekeeper or "
        "importer liable for tobacco products duty at the per-kilogram rate "
        "in row 5 of the Tobacco Products Duty Act 1979 Schedule 1 "
        "table. Wholesalers and retailers supply 0. Defaults to 0."
    )
    entity = Firm
    definition_period = YEAR
    hidden_input = True
    value_type = float
    unit = "kilogram"
    reference = "https://www.legislation.gov.uk/ukpga/1979/7/schedule/1"
