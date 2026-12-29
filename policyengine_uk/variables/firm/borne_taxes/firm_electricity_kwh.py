from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_electricity_kwh(Variable):
    value_type = float
    entity = Firm
    label = "Electricity bought by the firm from a supplier"
    documentation = (
        "Kilowatt hours of grid electricity a licensed supplier sold the firm "
        "in the year. The energy bill levies (firm_energy_levies_borne) are "
        "charged on it: the supplier is liable and the firm bears them "
        "through its bill. Defaults to 0, which charges no levy on "
        "electricity. A firm on a licensed supply enters its kilowatt hours "
        "here as well as in the climate change levy input "
        "(firm_ccl_electricity_kwh). The two can differ. Electricity exempt "
        "from the climate change levy, such as that used in metal and mineral "
        "processes or in electrolysis, still bears the bill levies. Electricity "
        "from a supplier that needs no licence can bear the climate change levy "
        "and does not bear the Renewables Obligation, Contracts for Difference "
        "or Capacity Market charges, which fall on licensed suppliers "
        "(Electricity Act 1989 s.6(9)). Leave it out, with electricity "
        "the firm generates itself or takes by private wire. All of it is "
        "taken to be used in firm_region; a firm with sites in Great Britain "
        "and in Northern Ireland should be split. Negative values count as 0."
    )
    definition_period = YEAR
    default_value = 0
    hidden_input = True
    unit = "kWh"
    reference = "https://www.legislation.gov.uk/uksi/2015/1947/article/7"
