from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_cigarette_sticks(Variable):
    label = "Cigarettes the firm releases for consumption"
    documentation = (
        "Number of cigarettes the firm itself releases for consumption in "
        "the UK in the year, as the manufacturer, warehousekeeper or "
        "importer liable for tobacco products duty (Tobacco Products Duty "
        "Act 1979 s.2; Excise Goods (Holding, Movement and Duty Point) "
        "Regulations 2010 regs 5, 6, 8 and 10 to 12). Counted as for duty "
        "under Tobacco Products Duty Act 1979 s.4: a cigarette longer than "
        "8 cm, excluding any filter or mouthpiece, counts as one for the "
        "first 8 cm and one for each further 3 cm or part. Wholesalers and "
        "retailers supply 0. Exports and duty-suspended stock are not released for "
        "consumption. Defaults to 0."
    )
    entity = Firm
    definition_period = YEAR
    hidden_input = True
    value_type = float
    reference = (
        "https://www.legislation.gov.uk/ukpga/1979/7/section/2",
        "https://www.legislation.gov.uk/ukpga/1979/7/section/4",
        "https://www.legislation.gov.uk/uksi/2010/593/regulation/5",
        "https://www.legislation.gov.uk/uksi/2010/593/regulation/6",
        "https://www.legislation.gov.uk/uksi/2010/593/regulation/11",
        "https://www.legislation.gov.uk/uksi/2010/593/regulation/12",
    )
