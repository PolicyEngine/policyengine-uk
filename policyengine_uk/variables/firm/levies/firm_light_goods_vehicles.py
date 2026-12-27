from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_light_goods_vehicles(Variable):
    value_type = float
    entity = Firm
    label = "Light goods vehicles at the standard vehicle excise duty rate"
    documentation = (
        "Number of vans (light goods vehicles up to 3,500kg) registered in the "
        "firm's name, first registered on or after 1 March 2001, that pay the "
        "standard light goods vehicle rate of vehicle excise duty (Vehicle "
        "Excise and Registration Act 1994 Sch 1 paras 1H and 1J(a)). Count a "
        "van kept for part of the year as a fraction, an approximation. Leave "
        "out lower-emission vans (Euro 4 vans first registered from 1 March "
        "2003 to 31 December 2006 and Euro 5 vans from 2009 and 2010) and, from "
        "2025-26, electric vans first registered in the same periods, which pay "
        "the reduced rate (para 1J(b)) and go in "
        "firm_light_goods_vehicles_reduced_rate; electric vans before 2025-26, "
        "which were exempt; vans exempt from vehicle tax, such as those used "
        "by an organisation providing transport for disabled people; vans "
        "first registered before March 2001; and vans the firm "
        "leases from others that are registered to the lessor, which count in "
        "the lessor's own row. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    reference = (
        "https://www.legislation.gov.uk/ukpga/1994/22/schedule/1/part/IB",
        "https://www.legislation.gov.uk/ukpga/2023/1/section/10",
        "https://www.gov.uk/vehicle-exempt-from-vehicle-tax",
    )
