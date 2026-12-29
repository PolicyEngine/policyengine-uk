from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *

BANDS = ("band_a", "band_b", "band_c")
EMISSIONS_CLASSES = ("euro_6", "not_euro_6")


class firm_hgv_road_user_levy(Variable):
    value_type = float
    entity = Firm
    label = "Heavy goods vehicle road user levy on the firm"
    documentation = (
        "Heavy goods vehicle road user levy on the UK-registered heavy goods "
        "vehicles registered in the firm's name (HGV Road User Levy Act "
        "2013): each firm_hgv_levy_vehicles_<band>_<class> input times the "
        "yearly rate for its weight band and Euro 6 class (Sch 1 para 5). "
        "The levy is charged for the periods for which the vehicle is "
        "charged to vehicle excise duty (s.5(2)). New rates come into force "
        "on 1 April; the model charges one 12-month licence a vehicle at the "
        "rate in force on 30 April. The 2027-28 "
        "rates are announced, not yet law. The £1 rate of vehicle excise duty "
        "on goods vehicle licences taken out from 1 July 2026 to 30 June 2027 "
        "(Taxation (Energy and Vehicles) Act 2026 s.3) leaves the levy "
        "unchanged: a vehicle on such a licence is still charged to duty, so "
        "the full levy is due. Negative inputs count as 0. Not modelled: "
        "half-yearly licences, each at 60% of the yearly rate; years before "
        "2024-25, which give 0 (the three-band rates start on 1 August 2023, "
        "after an exempt period, and the earlier levy had 11 bands); and "
        "vehicles registered to a lessor, which the lessor's row carries."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2013/7/section/1",
        "https://www.legislation.gov.uk/ukpga/2013/7/section/5",
        "https://www.legislation.gov.uk/ukpga/2013/7/schedule/1",
        "https://www.legislation.gov.uk/ukpga/2026/26/section/3/enacted",
    )

    def formula_2024(firm, period, parameters):
        rate = parameters(period).gov.dft.hgv_road_user_levy.yearly_rate
        levy = 0
        for emissions_class in EMISSIONS_CLASSES:
            for band in BANDS:
                vehicles = firm(
                    f"firm_hgv_levy_vehicles_{band}_{emissions_class}", period
                )
                levy = levy + max_(vehicles, 0) * rate[emissions_class][band]
        return levy
