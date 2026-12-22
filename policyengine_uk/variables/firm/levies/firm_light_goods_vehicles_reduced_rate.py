from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_light_goods_vehicles_reduced_rate(Variable):
    value_type = float
    entity = Firm
    label = "Light goods vehicles at the reduced vehicle excise duty rate"
    documentation = (
        "Number of vans (light goods vehicles up to 3,500kg, first registered "
        "on or after 1 March 2001) registered in the firm's name that pay the "
        "reduced light goods vehicle rate of vehicle excise duty (Vehicle "
        "Excise and Registration Act 1994 Sch 1 para 1J(b)): pre-2007 "
        "lower-emission vans (first registered from 1 March 2003 to 31 "
        "December 2006 and meeting the para 1K emission limits), post-2008 "
        "lower-emission vans (first registered in 2009 or 2010, compression "
        "ignition, para 1M) and, for licences taken out from 1 April 2025, "
        "pre-2011 electric vans first registered in the same periods (para "
        "1N). Before 2025-26 leave the electric ones out: they were exempt. "
        "Leave out vans exempt from vehicle tax and those in "
        "firm_light_goods_vehicles. Count a van kept for part of the year as "
        "a fraction, an approximation. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    reference = (
        "https://www.legislation.gov.uk/ukpga/1994/22/schedule/1/part/IB",
        "https://www.legislation.gov.uk/ukpga/2023/1/section/10",
        "https://www.gov.uk/vehicle-exempt-from-vehicle-tax",
        "https://www.gov.uk/vehicle-tax-rate-tables/other-vehicle-tax-rates",
    )
