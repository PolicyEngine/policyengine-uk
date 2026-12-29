from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_hgv_levy_vehicles_band_b_not_euro_6(Variable):
    value_type = float
    entity = Firm
    label = "Heavy goods vehicles in HGV road user levy band B, not Euro 6"
    documentation = (
        "Number of UK-registered heavy goods vehicles registered in the firm's "
        "name, in band B (a revenue weight over 31,000kg up to 38,000kg; HGV "
        "Road User Levy Act 2013 Sch 1 para 5 and Table 1B, adding the weight "
        "of a trailer of 4,000kg or more drawn by a rigid vehicle), that do not "
        "meet the Euro 6 emissions standard, on which the levy is charged for "
        "a 12-month licence period. Leave out vehicles on which no levy is "
        "charged: zero-emission vehicles, which Vehicle Excise and "
        "Registration Act 1994 Sch 2 para 20G(1) and (1A) exempt from vehicle "
        "excise duty, so they are not UK heavy goods vehicles (s.2(1)(a)) and "
        "no levy is due (s.5(2)); vehicles at the basic goods vehicle rate, "
        "including tractive units (Heavy Goods Vehicles (Charging for the Use "
        "of Certain Infrastructure on the Trans-European Road Network) "
        "Regulations 2014, SI 2014/326, para 11(2)); those under a trade "
        "licence (s.8); and vehicles the firm leases from others that are "
        "registered to the lessor, which count in the lessor's own row. Count "
        "a vehicle kept for part of the year as a fraction, an approximation. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    reference = (
        "https://www.legislation.gov.uk/ukpga/2013/7/section/5",
        "https://www.legislation.gov.uk/ukpga/2013/7/section/8",
        "https://www.legislation.gov.uk/ukpga/2013/7/schedule/1",
    )
