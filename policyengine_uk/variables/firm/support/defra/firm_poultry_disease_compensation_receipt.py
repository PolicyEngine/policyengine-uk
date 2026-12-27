from policyengine_uk.model_api import *


class firm_poultry_disease_compensation_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Compensation received for poultry culled to control disease"
    documentation = (
        "An amount supplied, not a computed rule: compensation Defra paid "
        "the firm in the year for poultry culled to control avian influenza "
        "or other notifiable disease. It is Exchequer support. The law pays "
        "100% of a healthy bird's value immediately before slaughter, and "
        "nothing for diseased birds or birds already dead (Animal Health Act "
        "1981 Sch. 3 para. 5). The value per bird comes from the Defra and "
        "APHA poultry valuation tables, by production system and age; they "
        "were last updated on 17 December 2026 with November 2026 data, and "
        "are revised five times a year. The tables were read, but a firm "
        "dataset holds no culls by production system and age, so the firm "
        "supplies the amount: healthy birds culled times their table value. "
        "Defaults to 0. It is not netted off any tax."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1981/22/schedule/3/paragraph/5",
        "https://www.gov.uk/government/publications/poultry-valuation-tables",
    )
