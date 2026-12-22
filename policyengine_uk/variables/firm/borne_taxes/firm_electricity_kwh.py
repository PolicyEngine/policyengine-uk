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
        "through its bill. Unless supplied, it equals "
        "firm_ccl_electricity_kwh, the electricity in taxable supplies for "
        "climate change levy. That input leaves out electricity exempt from "
        "the levy, such as electricity used in metal and mineral processes or "
        "in electrolysis, which still bears the energy bill levies, so a "
        "heavy user should supply this variable itself. It may also include "
        "taxable supplies that do not come from a licensed supplier and bear "
        "no bill levies. Leave out electricity "
        "the firm generates itself or takes by private wire. All of it is "
        "taken to be used in firm_region; a firm with sites in Great Britain "
        "and in Northern Ireland should be split. Negative values count as 0."
    )
    definition_period = YEAR
    unit = "kWh"
    reference = "https://www.legislation.gov.uk/uksi/2015/1947/article/7"

    def formula(firm, period, parameters):
        return firm("firm_ccl_electricity_kwh", period)
